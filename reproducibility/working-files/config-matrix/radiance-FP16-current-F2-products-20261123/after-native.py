from pathlib import Path
import json, subprocess, time, hashlib
out = Path(__file__).resolve().parent
source = out.parent / 'radiance-FP16-current-F2-20261123'
receipt = out / 'queue.json'
script = out / 'run.py'
script_sha = hashlib.sha256(script.read_bytes()).hexdigest()
while True:
    proof = source / 'original-fidelity-v2-verification.json'
    launch = json.loads((source / 'launch-v2.json').read_text())
    fidelity = json.loads(proof.read_text()) if proof.exists() else {}
    if 'Traceback' in (source / 'fidelity-v2.log').read_text():
        receipt.write_text(json.dumps(dict(status='failed_fidelity_gate', script_sha256=script_sha), indent=2)+'\n')
        raise SystemExit(1)
    if launch['status'] == 'native_terminal_pending_original_source_hardware_and_product_audits':
        assert launch['all_actual_rows_compiled'] and launch['framework_returncode'] == 0
        if fidelity.get('status') == 'passed_complete_original_FP16_compute_memory_and_annotations_with_explicit_trace_enumeration_change':
            break
    receipt.write_text(json.dumps(dict(status='waiting_original_FP16_native_and_full_hardware_fidelity', native_status=launch['status'], fidelity_status=fidelity.get('status'), script_sha256=script_sha), indent=2)+'\n')
    time.sleep(15)
assert hashlib.sha256(script.read_bytes()).hexdigest() == script_sha
receipt.write_text(json.dumps(dict(status='running_actual_FP16_SDK_resources_full_RTL_consumer', script_sha256=script_sha), indent=2)+'\n')
with (out / 'run.log').open('w') as log:
    run = subprocess.run(['python3', str(script)], stdout=log, stderr=subprocess.STDOUT)
receipt.write_text(json.dumps(dict(status='terminal', returncode=run.returncode, script_sha256=script_sha), indent=2)+'\n')
raise SystemExit(run.returncode)
