from pathlib import Path
import hashlib
import json
import re
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
hashes = {}


def digest(path):
    path = str(Path(path).resolve())
    if path not in hashes:
        h = hashlib.sha256()
        with Path(path).open('rb') as stream:
            for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
                h.update(block)
        hashes[path] = h.hexdigest()
    return hashes[path]


initialpath, linkpath = out / 'verification.json', out / 'link-v2-verification.json'
initial, linked = load(initialpath), load(linkpath)
assert initial['status'] == 'failed_actual_full_SDK_metasim_build'
assert linked['status'] == 'passed_fresh_native_publication_full_SDK_metasim_generation_and_consistent_toolchain_link'
for proof in [initial, linked]:
    assert all(digest(p) == h for p, h in proof['input_sha256'].items())
assert linked['returncode'] == 0 and linked['all_compiled_objects_unchanged']
assert len(linked['compiled_objects_sha256']) == linked['compiled_object_count'] == 130
assert all(digest(p) == h for p, h in linked['compiled_objects_sha256'].items())
assert digest(out / 'SDK-build.log') == initial['build_log_sha256']
assert digest(out / 'system-link-v2.log') == linked['link_log_sha256']
executable = out / 'Vresource-metasim'
assert digest(executable) == linked['executable_sha256'] and executable.stat().st_mode & 0o111
symbols = subprocess.run(['/usr/bin/nm', '-C', str(executable)], capture_output=True, text=True)
assert symbols.returncode == 0
assert all(s in symbols.stdout for s in ['source_value()', 'entry(int, char**)', 'Vemul::eval_step()'])
dependencies = subprocess.run(['/usr/bin/ldd', str(executable)], capture_output=True, text=True)
(out / 'dynamic-dependencies.log').write_text(dependencies.stdout + dependencies.stderr)
assert dependencies.returncode == 0 and 'not found' not in dependencies.stdout
for line in dependencies.stdout.splitlines():
    match = re.search(r'=> (/\S+) \(', line) or re.match(r'\s*(/\S+) \(', line)
    if match:
        digest(match[1])
nativepath = out / 'generated/.goldengate-circt-complete.json'
native = load(nativepath)
assert native['version'] == 2
binary = native['request']['compiler']['binary']
assert digest(binary['path']) == binary['sha256'] == initial['compiler']['sha256']
assert all(digest(v['path']) == v['sha256'] for v in native['outputs'].values())
assert all(digest(p) == h for p, h in native['resource_dependencies'].items())
fixturepath = base / 'production-resource-entrypoint-20261122/fixture.json'
fixture = load(fixturepath)
originalpath = Path(fixture['original_row'])
original = load(originalpath)
assert digest(originalpath) == fixture['original_row_sha256']
assert original['target'] == 'chipyard.GCDHLSRocketConfig' and original['status'] == 'compiled'
source = fixturepath.parent / 'input'
assert all(digest(source / n) == h for n, h in fixture['inputs'].items())
assert digest(source / 'FireSim.fir') == native['request']['firrtl']['sha256']
assert digest(source / 'FireSim.anno.json') == native['request']['annotations']['sha256']


def body_hash(path):
    h, seen, count = hashlib.sha256(), False, 0
    with path.open('rb') as stream:
        for line in stream:
            if re.match(rb'^  (?:module|extmodule)\s', line):
                seen, count = True, count + 1
            if seen:
                h.update(line)
    assert seen
    return h.hexdigest(), count


oldfir = Path(original['input_dir']) / 'FireSim.fir'
assert digest(oldfir) == original['inputs']['FireSim.fir']
before, after = body_hash(oldfir), body_hash(source / 'FireSim.fir')
assert before == after and before[0] == fixture['module_body_sha256']
for path, expected in [(root / '.classpath_cache/firechip.jar', '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'),
                       (root / '.local/goldengate-circt-tests/goldengate-print-binding-test', '840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45')]:
    assert digest(path) == expected
for path in [Path(__file__), initialpath, linkpath, nativepath, fixturepath,
             out / 'dynamic-dependencies.log', out / 'symbols.log']:
    digest(path)
record = dict(status='passed_independent_fresh_native_resource_publication_full_SDK_metasim_link_audit',
    input_sha256=hashes, compiler_sha256=binary['sha256'], original_hardware_definitions=before[1],
    original_hardware_bodies_byte_identical=True, compiled_objects_and_archives=130,
    executable_sha256=digest(executable), packaged_Cpp_symbol_present=True,
    full_SDK_entry_and_FPGATop_emul_symbols_present=True, dynamic_libraries_resolved=True,
    scope='Actual original complete HLS GCD hardware with annotation-only auxiliary resource fixture. Fresh e99 production native compile/publication, actual unmodified SDK Makefile.resources full emul and real Firechip driver generation/compilation, all130objects/archives unchanged across consistent system-toolchain relink. Original mixed-toolchain and missing-library-path failures retained. Complete original hardware bytes, native publisher outputs/resources, executable and actual packaged C++/driver/emul symbols independently rehashed. Dynamic dependencies resolve; no executable runtime, workload/boot, new target/matrix cell, FPGA or wholematrix proof.',
    full_matrix_complete=False)
(out / 'independent-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], len(hashes), 'artifacts', flush=True)
