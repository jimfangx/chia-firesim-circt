from pathlib import Path
import hashlib,json,shlex,subprocess
from datetime import datetime,timezone

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
terminal=json.loads((out/'terminal.json').read_text())
launch=json.loads((out/'launch.json').read_text())
rows=sorted(out.glob('rows/*/result.json'))
assert len(rows)==8
record={'scope':'Repaired original seven-core ClusterConfig remaining eight baseline platforms, pinned compiler/frontend. F2/Vitis are separately recorded in the cluster repair verification. Full crossbar incomplete.',
 'cases':[],'complete':False,'full_matrix_complete':False,
 'terminal_receipt_sha256':digest(out/'terminal.json')}
for p in rows:
 row=json.loads(p.read_text());assert row['status']=='compiled'
 command=row['command'];dest=Path(command[command.index('--output-dir')+1])
 assert digest(command[0])==row['compiler_sha256']
 assert all(digest(dest/n)==h for n,h in row['products'].items())
 assert all(digest(Path(row['input_dir'])/n)==h for n,h in row['inputs'].items())
 cpp=out/f"sdk-{row['platform']}.cpp"
 assert not cpp.exists()
 cpp.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes())
 dep=cpp.with_suffix('.d')
 sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check',
  '-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),
  '-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(cpp)]
 run=subprocess.run(sdk,cwd=root,capture_output=True,text=True)
 cpp.with_suffix('.log').write_text(run.stdout+run.stderr)
 assert run.returncode==0,run.stderr[-3000:]
 deps=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1])
 record['cases'].append({'platform':row['platform'],'receipt':str(p),'receipt_sha256':digest(p),
  'compiler_sha256':row['compiler_sha256'],'frontend_sha256':row['frontend_sha256'],
  'sdk_command':sdk,'sdk_returncode':run.returncode,
  'sdk_input_sha256':{str(Path(q).resolve()):digest(q) for q in deps}})
 (out/'sdk-verification.json').write_text(json.dumps(record,indent=2)+'\n')
 print('ClusterConfig SDK',row['platform'],'passed',flush=True)
assert {c['platform'] for c in record['cases']}=={'u200','u250','u280','vcu118','f1','nitefury','corigin','v80'}
record.update(complete=True,completed_utc=datetime.now(timezone.utc).isoformat())
(out/'sdk-verification.json').write_text(json.dumps(record,indent=2)+'\n')
status_path=root/'.local/config-matrix/status.json';status=json.loads(status_path.read_text())
status['library_cluster_remaining_platforms']={'verification':str(out/'sdk-verification.json'),
 'verification_sha256':digest(out/'sdk-verification.json'),'compiled_and_sdk':8,
 'scope':record['scope'],'complete':True}
status_path.write_text(json.dumps(status,indent=2)+'\n')
