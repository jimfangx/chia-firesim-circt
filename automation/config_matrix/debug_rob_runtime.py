#!/usr/bin/env python3
"""Build the literal DebugROB backend and optionally link the actual F2 driver.

This never opens an FPGA. Runtime validation remains separate from linking.
The current factory handles DebugROB-only source endpoints on one PeekPoke
controller; mixed SPI/DebugROB needs one shared STEP coordinator first.
"""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess

from debug_rob_backend import generate
from matrix import digest, write_json
from source_backend_sdk import copy_sdk

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'automation/config_matrix/reference/debug_rob'


def build(args):
    source, candidate, out = (p.resolve() for p in (args.elaboration, args.candidate, args.output))
    out.mkdir(parents=True, exist_ok=False)
    metadata = list(source.glob('*.debugrob.json'))
    assert len(metadata) == 1 and not list(source.glob('*.spiflash.json'))
    generation = generate(metadata[0], source / 'FireSim.anno.json', out / 'backend')
    meta = generation['metadata']
    pp = [a['widgetConstructorKey'] for a in json.loads((source / 'FireSim.anno.json').read_text())
          if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
    assert len(pp) == 1
    assert {p['name'] for p in pp[0]['peeks']} == {e['request'] for e in meta['endpoints']}
    assert {p['name'] for p in pp[0]['pokes']} == {'reset'} | {e['response'] for e in meta['endpoints'] if e['response']}
    header = candidate / 'FireSim-generated.const.h'
    assert all(e['request'] in header.read_text() and (not e['response'] or e['response'] in header.read_text())
               for e in meta['endpoints'])
    row_file = candidate.parent / 'result.json'
    row = json.loads(row_file.read_text())
    assert row['status'] == 'compiled' and Path(row['input_dir']).resolve() == source
    assert all(digest(candidate / p) == h for p, h in row['products'].items())
    assert all(digest(source / p) == h for p, h in row['inputs'].items())
    copy_sdk(out / 'sdk')
    sdk_source = ROOT / 'sims/firesim/sim/midas/src/main/cc'
    for name in ['verilog', 'resources']:
        (out / name).symlink_to(sdk_source.parent / name, target_is_directory=True)
    runtime = out / 'runtime'
    runtime.mkdir()
    for name in ['debug_rob_cycle_coordinator.h', 'source_debug_rob.h', 'debug_rob_host_runtime.h',
                 'firesim_top.cc', 'pop_output_defaults.cc']:
        shutil.copy2(REFERENCE / name, runtime / name)
    for name in ['debug_rob_access.h', 'debug_rob_endpoints.h']:
        shutil.copy2(out / 'backend' / name, runtime / name)
    generated = out / 'generated'
    generated.mkdir()
    for p in candidate.iterdir():
        if p.suffix in ('.h', '.vh'):
            shutil.copy2(p, generated / p.name)
    probe = out / 'backend/link-probe.cpp'
    probe.write_text('#include "VDebugROBSourceTop.h"\n#include "verilated.h"\n'
                     'int main(){VerilatedContext context;context.threads(1);'
                     'VDebugROBSourceTop model(&context);model.clocks=0;model.eval();model.final();}\n')
    vsrc = ROOT / 'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'
    csrc = ROOT / 'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'
    files = [Path(__file__), metadata[0], source / 'FireSim.anno.json', header, row_file,
             out / 'backend/generation.json', out / 'sdk-overlay.json', vsrc, csrc]
    files += [p for p in REFERENCE.iterdir() if p.is_file()]
    pins = {str(p): digest(p) for p in files}
    record = {'status': 'running', 'input_sha256': pins, 'steps': [], 'metadata': meta,
              'native_compiler_sha256': row['compiler_sha256'], 'fpga_opened': False,
              'scope': 'Generated literal original DebugROB SV/DPI host backend, isolated SDK '
                       'wide-poke buffer fix, source event coordinator and scheduler integration. '
                       'Optional actual F2 driver link. Linked binaries are not executed; '
                       'whole-core runtime/firmware and mixed source backends remain separate.',
              'full_matrix_complete': False}
    env = dict(os.environ)
    env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env.get('PATH', '')

    def save():
        assert all(digest(p) == h for p, h in pins.items())
        write_json(out / 'verification.json', record)

    def run(name, command, cwd=ROOT):
        command = list(map(str, command))
        with (out / (name + '.log')).open('w') as log:
            result = subprocess.run(command, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)
        record['steps'].append({'name': name, 'command': command, 'returncode': result.returncode,
                                'log_sha256': digest(out / (name + '.log'))})
        save()
        if result.returncode:
            raise RuntimeError(name + ' failed: ' + str(out / (name + '.log')))
        print(name, 'passed', flush=True)

    save()
    model = out / 'backend-model'
    run('source-model', [ROOT / '.conda-env/bin/verilator', '--cc', '--exe', '--build', '--assert',
        '--no-timing', '-Wno-fatal', '-j', str(args.jobs), '--top-module', 'DebugROBSourceTop',
        '--Mdir', model, '-CFLAGS', '-std=c++17 -O2', '-LDFLAGS', '-Wl,--wrap=debug_rob_pop_trace',
        out / 'backend/DebugROBSourceTop.sv', vsrc, csrc, runtime / 'pop_output_defaults.cc', probe])
    libraries = [model / n for n in ['VDebugROBSourceTop__ALL.a', 'debug_rob.o', 'pop_output_defaults.o',
                                     'verilated.o', 'verilated_dpi.o', 'verilated_threads.o']]
    assert all(p.is_file() for p in libraries)
    record['backend_products'] = {str(p): digest(p) for p in libraries}
    flags = ['-DFIRESIM_SOURCE_DEBUG_ROB', '-I' + str(runtime), '-I' + str(model),
             '-I' + str(ROOT / '.conda-env/share/verilator/include'),
             '-I' + str(ROOT / '.conda-env/share/verilator/include/vltstd')]
    record['runtime_cxx_flags'] = flags
    if args.build_f2_driver:
        assert row['platform'] == 'f2'
        fragment = ROOT / 'generators/firechip/chip/src/main/makefrag/firesim/driver.mk'
        library = ROOT / 'sims/firesim/sim/make/library.mk'
        if any(c.isspace() for c in str(ROOT) + str(out)):
            raise ValueError('Make fragment import requires paths without whitespace')
        query = out / 'query.mk'
        query.write_text(f'chipyard_dir := {ROOT}\nRISCV := {ROOT}/.conda-env/riscv-tools\n'
            f'GENERATED_DIR := {generated}\nfiresim_base_dir := {ROOT}/sims/firesim/sim\n'
            f'GOLDENGATE_COMPILER := circt\ninclude {fragment}\ninclude {library}\nquery:\n' +
            ''.join(f'\t$(file >{out / (n + ".txt")},$({n}))\n' for n in
                    ['DRIVER_CC', 'common_cxx_flags', 'common_ld_flags']) + '\t@:\n')
        run('driver-fragment', ['make', '-s', '-f', query, 'query'])
        driver = shlex.split((out / 'DRIVER_CC.txt').read_text())
        normal_top = str(ROOT / 'generators/firechip/chip/src/main/cc/firesim/firesim_top.cc')
        assert driver.count(normal_top) == 1
        driver = [str(runtime / 'firesim_top.cc') if p == normal_top else p for p in driver]
        driver += list(map(str, libraries))
        f2sdk = ROOT / 'sims/firesim/platforms/f2/aws-fpga-firesim-f2/sdk/userspace'
        cxx = flags + shlex.split((out / 'common_cxx_flags.txt').read_text())
        cxx += ['-O2', '-I' + str(ROOT / '.conda-env/include'), '-I' + str(f2sdk / 'include')]
        ld = shlex.split((out / 'common_ld_flags.txt').read_text())
        ld += ['-L' + str(ROOT / '.conda-env/lib'), '-Wl,-rpath,' + str(ROOT / '.conda-env/lib'),
               '-L' + str(f2sdk / 'lib'), '-lfpga_mgmt', '-lz', '-latomic', '-Wl,--wrap=debug_rob_pop_trace']
        compiler = ROOT / '.conda-env/bin/x86_64-conda-linux-gnu-c++'
        run('f2-driver', ['make', '-C', out / 'sdk', '--jobs=' + str(args.jobs), 'driver', 'MAIN=f2',
            'PLATFORM=f2', 'DRIVER_NAME=FireSim', 'GEN_FILE_BASENAME=FireSim-generated',
            'GEN_DIR=' + str(generated), 'OUT_DIR=' + str(out / 'driver'), 'CXX=' + str(compiler),
            'CXXFLAGS=' + shlex.join(cxx), 'LDFLAGS=' + shlex.join(ld), 'DRIVER=' + ' '.join(driver)])
        binary = out / 'driver/FireSim-f2'
        record['f2_driver'] = {'path': str(binary), 'sha256': digest(binary), 'executed': False}
    record.update(status='passed', all_invocations_finished=True)
    save()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elaboration', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=2)
    parser.add_argument('--build-f2-driver', action='store_true')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    build(args)
