from pathlib import Path
import datetime
import json
import subprocess
import time

out = Path(__file__).resolve().parent
parent = out.parent / 'tacit-current-F2-Vitis-final-audit-20261123/verification.json'
record = dict(status='waiting_for_independent_parent_audit', parent=str(parent),
              started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),
              scope='Launch the18remaining authorized Tacit baseline cells only after the independent two-cell source/native/SDK/resource/RTL audit succeeds. The native launcher rechecks every pinned proof input. Waiting, framework exit and queued cells are not compiler passes.',
              full_matrix_complete=False)


def save():
    (out / 'queue.json').write_text(json.dumps(record, indent=2) + '\n')


save()
while True:
    try:
        proof = json.loads(parent.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        time.sleep(5)
        continue
    if proof['status'] != 'passed_independent_original_TacitShuttle_F2_Vitis_source_repair_native_SDK_resources_full_RTL_audit':
        record.update(status='not_launched_parent_audit_failed', parent_status=proof['status'])
        save()
        raise SystemExit(1)
    break
record['status'] = 'running_native_launcher'
save()
with (out / 'launcher.log').open('w') as log:
    run = subprocess.run(['python3', str(out / 'run.py')], cwd='/scratch/jfx/fsim-circt', stdout=log, stderr=subprocess.STDOUT)
record.update(status='native_launcher_terminal_pending_actual_rows_audit', framework_returncode=run.returncode,
              finished_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat())
save()
raise SystemExit(run.returncode)
