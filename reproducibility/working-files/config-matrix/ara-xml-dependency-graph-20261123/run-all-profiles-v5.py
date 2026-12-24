from pathlib import Path
import subprocess,json,hashlib
out=Path(__file__).resolve().parent;root=Path('/scratch/jfx/fsim-circt');runner=out/'run-profile-v5.py';sha=hashlib.sha256(runner.read_bytes()).hexdigest();record=dict(status='running',runner_sha256=sha,cases=[],full_matrix_complete=False)
for selection in ['two-physical','two-verilator','four-physical','four-verilator']:
 command=['python3','-I',str(runner),selection]
 with (out/(selection+'-validated-v5.log')).open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record['cases'].append(dict(selection=selection,returncode=r.returncode));assert hashlib.sha256(runner.read_bytes()).hexdigest()==sha;(out/'all-profiles-verification-v5.json').write_text(json.dumps(record,indent=2)+'\n');print(selection,r.returncode,flush=True)
record['status']='passed_all_four_original_Ara_source_profile_dependency_analyses' if all(c['returncode']==0 for c in record['cases']) else 'failed_or_incomplete_source_profile_dependency_analyses';(out/'all-profiles-verification-v5.json').write_text(json.dumps(record,indent=2)+'\n');raise SystemExit(0 if record['status'].startswith('passed') else 1)
