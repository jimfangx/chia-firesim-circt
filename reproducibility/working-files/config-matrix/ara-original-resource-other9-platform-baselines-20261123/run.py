from pathlib import Path
import collections
import datetime
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


launchpath = out / 'launch.json'
record = load(launchpath)
assert record['status'] == 'prepared_waiting_for_parent_complete_RTL_consumers'
profilepath = base / 'ara-original-F2-source-profile-consumers-20261123/verification.json'
profile = load(profilepath)
assert profile['status'] == 'passed_all_four_original_Ara_F2_both_full_RTL_consumers_with_original_source_diagnostic_profile'
assert len(profile['cases']) == 4
assert all(len(c['consumers']) == 2 and all(r['status'] == 'passed' and r['returncode'] == 0
           for r in c['consumers']) for c in profile['cases'])
assert all(digest(p) == sha for p, sha in profile['input_sha256'].items())
assert digest(record['compiler']['path']) == record['compiler']['sha256']
assert digest(record['inventory']) == record['inventory_sha256']
assert digest(record['parent_F2_native_launch']) == record['parent_F2_native_launch_sha256']
for item in record['copied_immutable_inputs']:
    assert digest(item['original']) == item['original_sha256'] == digest(item['copy']) == item['copy_sha256']
record.update(status='running', parent_F2_consumer_proof=str(profilepath),
              parent_F2_consumer_proof_sha256=digest(profilepath),
              producer_sha256=digest(Path(__file__)),
              started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
launchpath.write_text(json.dumps(record, indent=2) + '\n')
with (out / 'run.log').open('w') as log:
    run = subprocess.run(record['command'], cwd=root, stdout=log, stderr=subprocess.STDOUT)
rows = [load(p) for p in out.glob('rows/*/result.json')]
counts = dict(collections.Counter(r['status'] for r in rows))
record.update(status='finished_pending_independent_actual_row_and_product_audit',
              framework_returncode=run.returncode, actual_rows=len(rows), row_counts=counts,
              all36_actual_rows_compiled=len(rows) == 36 and counts == {'compiled': 36},
              finished_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
launchpath.write_text(json.dumps(record, indent=2) + '\n')
print('Actual remaining Ara platform row statuses', counts, flush=True)
raise SystemExit(0 if run.returncode == 0 and record['all36_actual_rows_compiled'] else 1)
