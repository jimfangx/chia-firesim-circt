from pathlib import Path
import hashlib
import json
import os
import shlex
import subprocess
import sys
import types

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
toolpath = root / 'sims/firesim/sim/goldengate-circt/tools'
sys.path.insert(0, str(toolpath))
import firesim_compile_resources as pub

load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


fixturepath = base / 'production-resource-entrypoint-20261122/fixture.json'
fixture = load(fixturepath)
assert fixture['status'] == 'prepared_real_FireSim_HLS_annotation_only_publication_fixture'
source = fixturepath.parent / 'input'
assert all(digest(source / n) == h for n, h in fixture['inputs'].items())
compilerpath = base / 'ara-original-resource-native-support-20261123/compiler.json'
compiler = load(compilerpath)
binary = Path(compiler['path'])
assert digest(binary) == compiler['sha256']
sdk = root / 'sims/firesim/sim/midas/src/main/cc'
pins = {str(p): digest(p) for p in [Path(__file__), fixturepath, compilerpath, binary,
                                  sdk / 'Makefile', sdk / 'Makefile.resources',
                                  toolpath / 'firesim_compile_resources.py', toolpath / 'firesim_compile.py',
                                  toolpath / 'publication_resources.py', toolpath / 'verify_resource_headers.py',
                                  sdk / 'rtlsim/Makefrag-verilator']}
record = dict(status='running_fresh_native_production_publication', input_sha256=pins, compiler=compiler,
              scope='Original previously audited HLS GCD target plus unchanged annotation-only mixed-resource fixture. Fresh frozen e99 compilation through canonical production resource publisher, then actual unmodified SDK Makefile via Makefile.resources and real Firechip driver sources. Test full emul FPGATop C++ generation/link and resource linkage. Not a new target/matrix cell, boot/runtime, FPGA or wholematrix proof.',
              full_matrix_complete=False)
receiptpath = out / 'verification.json'
assert not receiptpath.exists()


def save():
    assert all(digest(p) == h for p, h in pins.items())
    receiptpath.write_text(json.dumps(record, indent=2) + '\n')


save()
prefix = root / '.conda-env/riscv-tools'
installation = pub.installation_identity(prefix)


def frozen_compiler(options):
    assert digest(binary) == compiler['sha256']
    return binary, {'binary': pub.record(binary), 'configuration': {
        'installation': installation, 'frozen_build_receipt': compiler['source_build_receipt'],
        'frozen_build_receipt_sha256': compiler['source_build_receipt_sha256']}}


pub.compiler = frozen_compiler
generated = out / 'generated'
options = types.SimpleNamespace(source_dir=root / 'sims/firesim/sim/goldengate-circt',
    build_root=out / 'unused-build-root', circt_prefix=prefix, build_type='Release',
    cxx_flags='', linker_flags='', jobs=1, input=source / 'FireSim.fir',
    annotations=source / 'FireSim.anno.json', output_dir=generated,
    base='FireSim-generated', platform='f2', platform_config=fixture['platform_config'],
    flags=['--nic-mode=normal'])
pub.compile_design(options)
nativepath = generated / '.goldengate-circt-complete.json'
native = load(nativepath)
assert native['version'] == 2 and all(pub.matches(v) for v in native['outputs'].values())
payload = load(generated / 'FireSim-generated.resource-payload.json')
assert payload['separate_c_cpp_units'] == ['helper.cpp']
assert 'helper.cpp' in (generated / 'FireSim-generated.dpi-sources.f').read_text()
for p in [nativepath, generated / 'FireSim-generated.resource-payload.json']:
    pins[str(p)] = digest(p)
record.update(status='fresh_native_publication_passed_preparing_actual_SDK_metasim',
              native_receipt_sha256=digest(nativepath))
save()
query = out / 'query.mk'
query.write_text('chipyard_dir := ' + str(root) + '\nRISCV := ' + str(prefix) +
    '\nGENERATED_DIR := ' + str(generated) + '\nfiresim_base_dir := ' + str(root / 'sims/firesim/sim') +
    '\nGOLDENGATE_COMPILER := circt\ninclude ' + str(root / 'generators/firechip/chip/src/main/makefrag/firesim/driver.mk') +
    '\ninclude ' + str(root / 'sims/firesim/sim/make/library.mk') + '\nquery:\n' +
    ''.join('\t$(file >' + str(out / (name + '.txt')) + ',$(' + name + '))\n'
            for name in ['DRIVER_CC', 'common_cxx_flags', 'common_ld_flags']) + '\t@:\n')
run = subprocess.run(['make', '--no-print-directory', '-f', str(query), 'query'], cwd=root, capture_output=True, text=True)
(out / 'query.log').write_text(run.stdout + run.stderr)
assert run.returncode == 0, run.stderr
driver = (out / 'DRIVER_CC.txt').read_text().strip()
cxxflags = (out / 'common_cxx_flags.txt').read_text().strip() + ' -I' + str(root / '.conda-env/include') + ' -O1 -g0'
ldflags = (out / 'common_ld_flags.txt').read_text().strip()
for path in shlex.split(driver):
    assert Path(path).is_file()
    pins[path] = digest(path)
command = ['make', '--no-print-directory', '-j1', '-f', 'Makefile.resources', 'verilator',
           'GEN_DIR=' + str(generated), 'OUT_DIR=' + str(out), 'GEN_FILE_BASENAME=FireSim-generated',
           'DRIVER_NAME=resource-metasim', 'PLATFORM=f2', 'DRIVER=' + driver,
           'CXX=/usr/bin/c++', 'CXXFLAGS=' + cxxflags, 'LDFLAGS=' + ldflags,
           'VERILATOR=' + str(root / '.conda-env/bin/verilator') + ' --main --timing --cc --exe',
           'VERILATOR_FLAGS=-Wno-fatal']
record.update(status='running_actual_full_SDK_metasim_build', command=command)
save()
env = dict(os.environ)
env['PATH'] = str(root / '.conda-env/bin') + ':' + env.get('PATH', '')
with (out / 'SDK-build.log').open('w') as log:
    run = subprocess.run(command, cwd=sdk, env=env, stdout=log, stderr=subprocess.STDOUT)
record.update(status='SDK_build_terminal_pending_actual_artifact_verification' if run.returncode == 0 else 'failed_actual_full_SDK_metasim_build',
              build_returncode=run.returncode, build_log_sha256=digest(out / 'SDK-build.log'))
save()
if run.returncode:
    raise SystemExit(run.returncode)
executable = out / 'Vresource-metasim'
assert executable.is_file() and executable.stat().st_mode & 0o111
symbols = subprocess.run(['nm', '-C', str(executable)], capture_output=True, text=True)
assert symbols.returncode == 0 and 'source_value()' in symbols.stdout
(out / 'symbols.log').write_text(symbols.stdout)
assert all(pub.matches(v) for v in native['outputs'].values())
record.update(status='passed_fresh_native_production_publication_and_actual_full_SDK_metasim_link',
              executable_sha256=digest(executable), packaged_Cpp_symbol_linked=True,
              SDK_entry_and_full_FPGATop_emul_linked=True, no_runtime_or_boot_claim=True)
save()
print(record['status'], flush=True)
