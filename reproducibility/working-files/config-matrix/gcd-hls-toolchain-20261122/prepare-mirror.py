from pathlib import Path
import hashlib, json, shutil

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source = json.loads((out / 'source-inputs.json').read_text())
assert all(digest(p) == h for p, h in source['source_sha256'].items())
generated = out / 'hls/proj_gcd_example/solution1/syn/verilog'
names = ['HLSGCDAccelBlackBox.v', 'HLSGCDAccelBlackBox_flow_control_loop_pipe.v']
assert sorted(p.name for p in generated.glob('*.v')) == sorted(names)
assert 'Finished Command csynth_design' in (out / 'hls/logs/hls_run_tcl.log').read_text()
mirror = out / 'mirror'
mirror.mkdir(exist_ok=False)
generators = mirror / 'generators'
generators.mkdir()
for path in (root / 'generators').iterdir():
    if path.name != 'chipyard':
        (generators / path.name).symlink_to(path, target_is_directory=path.is_dir())
resources = generators / 'chipyard/src/main/resources'
resources.mkdir(parents=True)
work = resources / 'hls'
work.mkdir()
for name in ['Makefile', 'run_hls.tcl', 'HLSAccel.cpp']:
    (work / name).write_bytes((out / 'hls' / name).read_bytes())
vsrc = resources / 'vsrc'
vsrc.mkdir()
cache = {'inputs': {name: digest(work / name) for name in ['Makefile', 'run_hls.tcl', 'HLSAccel.cpp']},
         'outputs': {}, 'source_generation_log_sha256': digest(out / 'hls/logs/hls_run_tcl.log')}
for name in names:
    destination = work / 'proj_gcd_example/solution1/syn/verilog' / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes((generated / name).read_bytes())
    cache['outputs'][str(destination.relative_to(work))] = digest(destination)
(work / 'generation-cache.json').write_text(json.dumps(cache, indent=2) + '\n')
binary = out / 'bin'
binary.mkdir()
wrapper = binary / 'vitis_hls'
wrapper.write_text('''#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
root=Path.cwd()
assert sys.argv[1:]==['run_hls.tcl'], 'Review unexpected HLS invocation'
manifest=json.loads((root/'generation-cache.json').read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(sha(root/p)==h for p,h in manifest['inputs'].items()), 'Original HLS sources changed; regenerate with the installed vendor tool'
assert all(sha(root/p)==h for p,h in manifest['outputs'].items()), 'Generated HLS RTL changed; regenerate and review'
print('Reusing exact source/constraint-bound Vitis2025.2 HLS generation',flush=True)
''')
wrapper.chmod(0o755)
result = {'status': 'prepared', 'mirror': str(mirror), 'original_hls_sources_modified': False,
          'generated_rtl_substituted': False,
          'input_sha256': source['source_sha256'],
          'generated_sha256': {str(generated / name): digest(generated / name) for name in names},
          'cache_sha256': digest(work / 'generation-cache.json'), 'wrapper_sha256': digest(wrapper),
          'scope': 'Mirror only the original HLS resource tree while exposing other generator resource paths through read-only-use symlinks. Original Scala constructor still executes its exact make command. The executable shim admits only the exact vendor-generated source/constraint-bound cached output; make copies its original two RTL files into the isolated mirror.'}
(out / 'mirror.json').write_text(json.dumps(result, indent=2) + '\n')
print('Isolated HLS resources prepared with original sources and exact vendor RTL', flush=True)
