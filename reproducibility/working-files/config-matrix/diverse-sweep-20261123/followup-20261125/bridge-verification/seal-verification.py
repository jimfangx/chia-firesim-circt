"""Verify the final receipts, retain the ledger, and retire successful outputs."""
import collections
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

work = Path(__file__).resolve().parent
root = work.parents[4]
sys.path.insert(0, str(root / 'automation/config_matrix'))
from matrix import complete_files


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


triage = json.loads((work.parent / 'failure-triage.json').read_text())
tacit = [r for r in triage if r['disposition'] == 'compiler_enum_component_dedup' and r['platform'] != 'vitis']
assert len(tacit) == 204
by_platform = collections.Counter()
tacit_compilers = collections.Counter()
for row in tacit:
    r = json.loads((work.parent / 'verification' / f"case-{row['index']}" / 'result.json').read_text())
    assert r['returncode'] == 0 and not r.get('activation_error') and r['products'] and r['candidate_removed'], row
    by_platform[row['platform']] += 1
    tacit_compilers[r['compiler_sha256']] += 1

release = sha(root / '.local/goldengate-circt-tests/goldengate-circt')
audit = json.loads((work / 'bridge-output-audit.json').read_text())
for index in (110, 114):
    assert any(r['index'] == index and r['compiler_sha256'] == release for r in audit)
assert '100% tests passed out of 6' in (work / 'component-ctest.log').read_text()
assert 'PASS CTC packet layout' in (work / 'ctc-packet-test/result.log').read_text()

report = {
    'compiler_sha256': release,
    'tacit_compiler_digests': dict(tacit_compilers),
    'tacit_non_vitis_passed': len(tacit),
    'tacit_by_platform': dict(by_platform),
    'bridge_audit': str(work / 'bridge-output-audit.json'),
    'release_option_audit': str(work / 'release-option-audit.json'),
    'component_tests': str(work / 'component-ctest.log'),
    'packet_test': str(work / 'ctc-packet-test/result.log'),
    'scope': 'Original inputs through native CIRCT RTL and driver generation, before Vivado. CTC adapter simulation and host constructor type check.'
}
(work / 'verification-summary.json').write_text(json.dumps(report, indent=2) + '\n')

with (work / 'cleanup.jsonl').open('a') as ledger:
    def commit(data):
        ledger.write(json.dumps(data, sort_keys=True) + '\n')
        ledger.flush()
        os.fsync(ledger.fileno())

    for path in sorted(work.glob('*/result.json')):
        run = json.loads(path.read_text())
        candidate = path.parent / 'candidate'
        if run['returncode'] or not candidate.is_dir():
            continue
        assert candidate.resolve() == candidate and candidate.is_relative_to(work)
        products, error = complete_files(candidate, 'f2')
        assert products and not error and products == run.get('products', products), path
        commit({'event': 'planned', 'receipt': str(path), 'receipt_sha256': sha(path),
                'products': products, 'candidate': str(candidate)})
        shutil.rmtree(candidate)
        commit({'event': 'removed', 'receipt': str(path), 'candidate': str(candidate)})

    packet = work / 'ctc-packet-test'
    if (packet / 'adapters.sv').is_file():
        h = sha(packet / 'adapters.sv')
        assert h == json.loads((work / 'release-option-audit.json').read_text())['ctc_packet_adapters_sha256']
        commit({'event': 'planned_packet_test_cleanup', 'adapters_sha256': h,
                'bench_sha256': sha(packet / 'CTCPacketTest.sv')})
        (packet / 'adapters.sv').unlink()
        if (packet / 'obj').is_dir():
            shutil.rmtree(packet / 'obj')
        commit({'event': 'packet_test_outputs_removed', 'adapters_sha256': h})
print(json.dumps(report, indent=2))
