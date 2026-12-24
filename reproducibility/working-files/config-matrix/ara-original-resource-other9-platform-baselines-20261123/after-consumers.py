from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import time

out = Path(__file__).resolve().parent
parent = out.parent / 'ara-original-F2-source-profile-consumers-20261123/verification.json'
record = dict(status='waiting_for_parent_consumer_proof', parent=str(parent),
              producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              scope='Queue the authorized36remaining Ara baseline cells after all8parent RTL consumers pass. The launcher independently rechecks proof hashes, exact inputs and compiler/frontend identity. Waiting or framework exit is not a compiled row.',
              full_matrix_complete=False)


def save():
    (out / 'queue.json').write_text(json.dumps(record, indent=2) + '\n')


save()
while True:
    try:
        proof = json.loads(parent.read_text())
    except json.JSONDecodeError:
        time.sleep(5)
        continue
    if proof['status'].startswith('failed'):
        record.update(status='not_launched_parent_consumer_failed', parent_status=proof['status'])
        save()
        raise SystemExit(1)
    if proof['status'] == 'passed_all_four_original_Ara_F2_both_full_RTL_consumers_with_original_source_diagnostic_profile':
        break
    time.sleep(5)
record.update(status='running_native_launcher',
              parent_proof_sha256=hashlib.sha256(parent.read_bytes()).hexdigest())
save()
with (out / 'launcher.log').open('w') as log:
    run = subprocess.run(['python3', str(out / 'run.py')], cwd='/scratch/jfx/fsim-circt', stdout=log, stderr=subprocess.STDOUT)
record.update(status='launcher_terminal_pending_actual_row_audit', framework_returncode=run.returncode,
              finished_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
save()
raise SystemExit(run.returncode)
