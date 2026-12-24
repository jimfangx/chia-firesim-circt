from pathlib import Path
import hashlib
import json
import re
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
tools = root / 'sims/firesim/sim/goldengate-circt/tools'
tool = tools / 'prepare_ara_resources.py'
manifest = tools / 'ara_sources.json'
positive = base / 'ara-canonical-resource-reproduction-20261123/verification.json'
proof = load(positive)
assert proof['status'] == 'prepared_exact_source_bound_Ara_resource'
assert all(D(p) == sha for p, sha in proof['input_sha256'].items())
original = base / 'ara-comments-preserved-20261123/AraBlackbox.complete-original.sv'
assert D(proof['bundle']) == D(original) == proof['bundle_sha256']
header = root / 'sims/firesim/sim/goldengate-circt/include/goldengate/KnownExternalModuleDependencies.h'
catalog = json.loads(re.search(r'R"ggjson\((.*?)\)ggjson"', header.read_text(), re.S)[1])
ara = [r for r in catalog['modules'] if r['defname'] == 'AraBlackbox']
assert len(ara) == 2 and all(r['source_sha256'] == proof['bundle_sha256'] for r in ara)
tree = base / 'ara-source-closure-audit-20261122/locked-source'
wrapper = tree / 'AraBlackbox.sv'
changed = out / 'changed-wrapper.sv'
changed.write_bytes(wrapper.read_bytes() + b'// changed source identity\n')
cases = []
for name, source_root, selected_wrapper, expected in [
    ('incomplete-checkout', root / 'generators/ara/ara', root / 'generators/ara/src/main/resources/ara/vsrc/AraBlackbox.sv', 'Missing locked Ara source:'),
    ('changed-wrapper', tree, changed, 'Locked Ara source changed: AraBlackbox.sv'),
]:
    output = out / name
    command = ['python3', str(tool), '--source-root', str(source_root), '--wrapper', str(selected_wrapper),
               '--filelist', str(root / 'generators/ara/ara_files.f'), '--verilator', str(root / '.conda-env/bin/verilator'),
               '--output', str(output)]
    run = subprocess.run(command, cwd=root, capture_output=True, text=True)
    log = out / (name + '.log')
    log.write_text(run.stdout + run.stderr)
    assert run.returncode != 0 and expected in run.stderr
    assert not output.exists(), 'Rejected source must not publish a partial bundle'
    cases.append(dict(name=name, command=command, returncode=run.returncode,
                      expected_diagnostic=expected, log_sha256=D(log), published_partial_output=False))
pins = {str(p): D(p) for p in [Path(__file__), tool, manifest, positive, Path(proof['bundle']), original, header, changed]}
record = dict(status='passed_canonical_Ara_resource_reproduction_and_source_identity_rejection_controls',
              input_sha256=pins, exact_final_bundle_sha256=proof['bundle_sha256'],
              source_files=345, original_profiles=2, both_compiler_signatures_match=True,
              unchanged_module_bodies=proof['unchanged_module_bodies'], cases=cases,
              scope='Canonical source packager reproduces the exact full original pragma-preserving bundle used by both source-bound Ara compiler signatures. Actual original incomplete checkout and changed wrapper reject before creating output. All original source hashes verified by packager; original dependency/clock, native target, SDK/RTL/runtime and matrix proofs remain separate.',
              full_matrix_complete=False)
assert all(D(p) == sha for p, sha in pins.items())
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], flush=True)
