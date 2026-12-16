#!/usr/bin/env python3
"""Run the original Chipyard HLS constructor in an isolated vendor environment.

The original Scala, Makefile, C++ algorithm and Tcl constraints are unchanged.
A local vitis_hls shim maps the original invocation to Vitis 2025.2's vitis-run.
Derived inventories use a Java launcher that changes only user.dir and PATH;
all targets, frontend classes, bridge recipes and source pins are retained.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HLS = ROOT / 'generators/chipyard/src/main/resources/hls'
NAMES = ['HLSGCDAccelBlackBox.v', 'HLSGCDAccelBlackBox_flow_control_loop_pipe.v']


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def symlink_others(source, destination, excluded):
    destination.mkdir(parents=True, exist_ok=True)
    for entry in source.iterdir():
        if entry.name not in excluded:
            (destination / entry.name).symlink_to(entry.resolve(), target_is_directory=entry.is_dir())


def prepare(args):
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    vendor = args.vitis_run.resolve()
    java = args.java.resolve()
    assert vendor.is_file() and java.is_file(), 'Missing actual vendor tool or Java executable'
    mirror = out / 'mirror'
    symlink_others(ROOT, mirror, {'generators', '.git'})
    symlink_others(ROOT / 'generators', mirror / 'generators', {'chipyard'})
    chipyard = mirror / 'generators/chipyard'
    original = ROOT / 'generators/chipyard'
    for relative, excluded in [('', {'src'}), ('src', {'main'}),
                               ('src/main', {'resources'}),
                               ('src/main/resources', {'hls', 'vsrc'})]:
        symlink_others(original / relative, chipyard / relative, excluded)
    resources = chipyard / 'src/main/resources'
    vsrc = resources / 'vsrc'
    symlink_others(original / 'src/main/resources/vsrc', vsrc, set(NAMES))
    hls = resources / 'hls'
    hls.mkdir()
    for name in ['HLSAccel.cpp', 'run_hls.tcl', 'Makefile']:
        shutil.copy2(HLS / name, hls / name)
    binary = out / 'bin'
    binary.mkdir()
    shim = binary / 'vitis_hls'
    # Admit exactly the original Makefile's invocation; do not replace its
    # algorithm or manufacture a hand-written behavioral RTL fallback.
    shim.write_text('#!/usr/bin/python3\nimport os,sys\n'
                    "if sys.argv[1:] != ['run_hls.tcl']: raise SystemExit('Unexpected original HLS invocation')\n"
                    f'os.execv({str(vendor)!r}, [{str(vendor)!r}, "--mode", "hls", "--tcl", "run_hls.tcl"])\n')
    shim.chmod(0o755)
    pins = {str(p): digest(p) for p in [vendor, java, Path(__file__).resolve(), shim,
            ROOT / 'generators/chipyard/src/main/scala/example/GCD.scala',
            ROOT / 'generators/chipyard/src/main/scala/config/MMIOAcceleratorConfigs.scala'] +
            [p / n for p in [HLS, hls] for n in ['HLSAccel.cpp', 'run_hls.tcl', 'Makefile']]}
    import os
    env = dict(os.environ)
    env['PATH'] = str(binary) + ':' + env.get('PATH', '')
    command = ['make', '-C', str(hls), 'default']
    with (out / 'generation.log').open('w') as log:
        run = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    record = {'status': 'generated' if run.returncode == 0 else 'generation_failed',
              'command': command, 'returncode': run.returncode, 'mirror': str(mirror),
              'java': str(java), 'vitis_run': str(vendor), 'input_sha256': pins,
              'generated_sha256': {}, 'scope': 'Unchanged original HLS make/C++/Tcl invoked with actual installed Vitis HLS through vitis-run. Isolated outputs; no target or algorithm substitution. No RTL implementation, FPGA bitstream or deployment.',
              'full_matrix_complete': False}
    if not run.returncode:
        for name in NAMES:
            generated = hls / 'proj_gcd_example/solution1/syn/verilog' / name
            copied = vsrc / name
            assert generated.read_bytes() == copied.read_bytes()
            record['generated_sha256'].update({str(p): digest(p) for p in [generated, copied]})
    assert all(digest(p) == h for p, h in pins.items()), 'Generation input changed'
    write(out / 'environment.json', record)
    if run.returncode:
        raise SystemExit(run.returncode)
    launcher = binary / 'java'
    launcher.write_text('#!/usr/bin/python3\nfrom pathlib import Path\nimport hashlib,json,os,subprocess,sys\n'
                        f'r=json.loads(Path({str(out / "environment.json")!r}).read_text())\n'
                        'def validate():\n'
                        " for p,h in dict(r['input_sha256'],**r['generated_sha256']).items():\n"
                        "  if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h: raise SystemExit('Pinned HLS environment changed: '+p)\n"
                        'validate()\nenv=dict(os.environ)\n'
                        f'env["PATH"]={str(binary)!r}+":"+env.get("PATH","")\n'
                        'run=subprocess.run([r["java"],"-Duser.dir="+r["mirror"]]+sys.argv[1:],env=env)\n'
                        'validate()\nraise SystemExit(run.returncode)\n')
    launcher.chmod(0o755)
    record['java_launcher'] = str(launcher)
    record['java_launcher_sha256'] = digest(launcher)
    write(out / 'environment.json', record)
    print('Original HLS vendor generation prepared:', out, flush=True)


def inventory(args):
    import chipyard_matrix
    source = args.parent.resolve()
    parent = json.loads(source.read_text())
    chipyard_matrix.verify_sources(parent)
    environment = args.environment.resolve()
    record = json.loads(environment.read_text())
    assert record['status'] == 'generated' and record['returncode'] == 0
    assert all(digest(p) == h for p, h in dict(record['input_sha256'], **record['generated_sha256']).items())
    assert digest(record['java_launcher']) == record['java_launcher_sha256']
    assert Path(parent['java']).resolve() == Path(record['java']).resolve()
    result = copy.deepcopy(parent)
    result['java'] = record['java_launcher']
    pins = dict(record['input_sha256'])
    pins.update(record['generated_sha256'])
    pins.update({str(environment): digest(environment),
                 record['java_launcher']: record['java_launcher_sha256']})
    for path, sha in pins.items():
        # verify_sources accepts absolute pins, including installed tool paths.
        result['sources'][path] = sha
    result['hls_environment'] = {'path': str(environment), 'sha256': digest(environment)}
    result['hls_parent_inventory'] = {'path': str(source), 'sha256': digest(source)}
    result['scope'] += ' Original HLS target constructor runs through pinned isolated actual vendor generation; Java user.dir changes only resource working directory. All parent target records and recipes retained.'
    chipyard_matrix.verify_sources(result)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists():
        raise ValueError('Choose a fresh inventory output')
    write(args.output, result)
    print('HLS-enabled inventory retains', len(result['targets']), 'targets', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    build = commands.add_parser('prepare')
    build.add_argument('--output', type=Path, required=True)
    build.add_argument('--vitis-run', type=Path, default=Path('/opt/Xilinx/2025.2/Vitis/bin/vitis-run'))
    build.add_argument('--java', type=Path, required=True)
    inv = commands.add_parser('inventory')
    inv.add_argument('--parent', type=Path, required=True)
    inv.add_argument('--environment', type=Path, required=True)
    inv.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    (prepare if args.command == 'prepare' else inventory)(args)


if __name__ == '__main__':
    main()
