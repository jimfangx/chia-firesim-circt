from pathlib import Path
import json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
compiler=json.loads((w/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256'];sources=[]
for p in(r/'.local/config-matrix/banked-llc-platforms-20261120').glob('rows/*/result.json'):
 d=json.loads(p.read_text())
 if d['target']=='chipyard.QuadChannelRocketConfig'and d['platform']=='vcu118':sources.append((p,d))
assert len(sources)==2;cases=[]
for source,row in sorted(sources):
 for bits,cap in[(4,8),(0,2)]:
  cmd=row['command'].copy();cmd[0]=compiler['path'];label=row['settings']['memory']+f'-ids{bits}-cap{cap}';out=w/label;cmd[cmd.index('--output-dir')+1]=str(out);cmd.append(f'--host-memory-id-reuse={bits},{cap}');inputs={str(Path(row['input_dir'])/name):value for name,value in row['inputs'].items()};assert all(matrix.digest(p)==v for p,v in inputs.items())
  with(w/(label+'.log')).open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  products,error=matrix.complete_files(out,'vcu118')if run.returncode==0 else({},'native compile failed')
  cases.append({'target':row['target'],'platform':'vcu118','settings':{**row['settings'],'host_id_reuse':{'idBits':bits,'maxFlight':cap}},'source_receipt':str(source),'source_receipt_sha256':matrix.digest(source),'frontend_sha256':row['frontend_sha256'],'input_sha256':inputs,'command':cmd,'returncode':run.returncode,'products':products,'error':error})
  matrix.write_json(w/'vcu118-replays.json',{'compiler':compiler,'cases':cases,'planned_cases':4,'all_invocations_finished':len(cases)==4});print('Actual QuadChannel VCU118 ID reuse',label,run.returncode,error,flush=True)
