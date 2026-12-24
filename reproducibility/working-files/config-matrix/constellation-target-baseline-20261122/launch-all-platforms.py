from pathlib import Path
import hashlib,json,shutil,subprocess
from datetime import datetime,timezone
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
summary=json.loads((out/'summary.json').read_text());sdk=json.loads((out/'sdk/verification.json').read_text())
assert summary['planned_rows']==summary['attempted_rows']==101 and summary['counts']=={'compiled':101} and summary['selection_complete']
assert sdk['verified_rows']==101 and sdk['selection_complete']
for name,source in [('summary-f2.json',out/'summary.json'),('sdk-f2.json',out/'sdk/verification.json'),('terminal-f2.json',out/'terminal.json')]:
 destination=out/name;assert not destination.exists();shutil.copy2(source,destination)
previous=json.loads((out/'terminal-f2.json').read_text())
cmd=list(previous['command'])
# Preserve the exact101target selection and all inputs, expanding only platforms.
assert cmd.count('--platform')==1
index=cmd.index('--platform');assert cmd[index+1]=='f2';cmd[index:index+2]=[]
inputs={str(p):D(p) for p in [Path(__file__),out/'summary-f2.json',out/'sdk-f2.json',out/'terminal-f2.json']}
record={'command':cmd,'input_sha256':inputs,'unique_selection_cells':1010,'already_verified_f2_cells':101,'new_platform_cells':909,'started_utc':datetime.now(timezone.utc).isoformat(),'all_invocations_finished':False,'scope':'Exact same101 original Constellation targets, compiler/frontend and baseline options on all ten platforms. Existing101F2 rows reused without recompilation. Three other source targets already have30separate platform cells. Remaining option axes and full Chipyard matrix stay separate.','full_matrix_complete':False}
(out/'launch-all-platforms.json').write_text(json.dumps(record,indent=2)+'\n')
with (out/'run-all-platforms.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record['native_returncode']=r.returncode
sdkcmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
with (out/'sdk-all-platforms.log').open('w') as log:s=subprocess.run(sdkcmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(sdk_command=sdkcmd,sdk_returncode=s.returncode,all_invocations_finished=True)
assert all(D(p)==h for p,h in inputs.items())
(out/'terminal-all-platforms.json').write_text(json.dumps(record,indent=2)+'\n');print('Remaining101NoC targets all-platform baseline terminal',r.returncode,s.returncode,flush=True)
raise SystemExit(r.returncode or s.returncode)
