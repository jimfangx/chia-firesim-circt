from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
initial = load(out / 'verification.json')
assert initial['status'] == 'failed_actual_full_SDK_metasim_build' and initial['build_returncode'] == 2
assert all(digest(p) == h for p, h in initial['input_sha256'].items())
failurelog = out / 'SDK-build.log'
assert digest(failurelog) == initial['build_log_sha256']
assert 'undefined reference to `__isoc23_' in failurelog.read_text()
model = out / 'generated/Vresource-metasim.csrc'
objects = {str(p): digest(p) for p in model.iterdir() if p.suffix in ['.o', '.a']}
assert len(objects) > 60 and str(model / 'helper.o') in objects
command = ['/usr/bin/make', '--no-print-directory', '-j1', '-C', str(model), '-f', 'Vemul.mk',
           'CXX=/usr/bin/c++', 'LINK=/usr/bin/c++',
           'LDFLAGS=-L' + str(root / '.conda-env/lib') + ' -Wl,-rpath,' + str(root / '.conda-env/lib')]
pins = {str(p): digest(p) for p in [Path(__file__), out / 'verification.json', failurelog,
                                  out / 'link-verification.json', out / 'system-link.log', model / 'Vemul.mk', model / 'Vemul_classes.mk',
                                  root / '.conda-env/share/verilator/include/verilated.mk']}
record = dict(status='running_actual_generated_SDK_link_with_consistent_system_toolchain',
              input_sha256=pins, command=command, compiled_objects_sha256=objects,
              scope='Fresh actual frozen e99 original HLS GCD plus annotation-only resource fixture. Full native publication and actual original SDK wrapper/Verilator emul generation compiled all fullFPGATop and real Firechip driver/resource objects. Initial final link selected the Conda-configured LINK despite explicit system CXX, causing glibc symbol mismatch. Reinvoke that same generated SDK makefile with consistent system CXX/LINK; require every compiled object/archive unchanged and actual packaged C++ symbol/full emul/driver linked. Explicit Conda dependency-library search/rpath accompany the system linker; both earlier missing-glibc and missing-library-path link failures are retained. No source substitution, target/matrix cell, runtime/boot or wholematrix claim.',
              full_matrix_complete=False)
proofpath = out / 'link-v2-verification.json'
assert not proofpath.exists()


def save():
    assert all(digest(p) == h for p, h in pins.items())
    proofpath.write_text(json.dumps(record, indent=2) + '\n')


save()
env = dict(os.environ)
env['PATH'] = '/usr/bin:/bin:' + str(root / '.conda-env/bin')
with (out / 'system-link-v2.log').open('w') as log:
    run = subprocess.run(command, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
log = (out / 'system-link-v2.log').read_text()
record.update(status='system_link_terminal_pending_artifact_verification' if run.returncode == 0 else 'failed_consistent_system_toolchain_SDK_link',
              returncode=run.returncode, link_log_sha256=digest(out / 'system-link-v2.log'))
save()
assert run.returncode == 0, log[-3000:]
assert ' -c ' not in log and '/usr/bin/c++' in log
assert all(digest(p) == h for p, h in objects.items())
executable = out / 'Vresource-metasim'
assert executable.is_file() and executable.stat().st_mode & 0o111
symbols = subprocess.run(['/usr/bin/nm', '-C', str(executable)], capture_output=True, text=True)
assert symbols.returncode == 0
for name in ['source_value()', 'entry(int, char**)', 'Vemul::eval_step()']:
    assert name in symbols.stdout, name
(out / 'symbols.log').write_text(symbols.stdout)
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/tools'))
import firesim_compile_resources as pub
native = load(out / 'generated/.goldengate-circt-complete.json')
assert all(pub.matches(v) for v in native['outputs'].values())
record.update(status='passed_fresh_native_publication_full_SDK_metasim_generation_and_consistent_toolchain_link',
              executable_sha256=digest(executable), packaged_Cpp_resource_symbol_linked=True,
              full_FPGATop_emul_and_real_Firechip_entry_linked=True, all_compiled_objects_unchanged=True,
              compiled_object_count=len(objects), runtime_and_boot_tested=False)
save()
print(record['status'], flush=True)
