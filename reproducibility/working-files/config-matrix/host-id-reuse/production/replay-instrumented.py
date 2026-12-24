from pathlib import Path
import json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
compiler=json.loads((w/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256'];sources=[]
for p in(r/'.local/config-matrix/banked-llc-options-20261120').glob('rows/*/result.json'):
 d=json.loads(p.read_text())
 if d['settings']['counter']=='WithAutoCounter'and d['settings']['prints']and d['settings']['ram']and d['settings']['threading']:sources.append((p,d))
assert len(sources)==2;cases=[]
for p,row in sorted(sources):
 cmd=row['command'].copy();cmd[0]=compiler['path'];label='instrumented-'+row['platform'];out=w/label;cmd[cmd.index('--output-dir')+1]=str(out);cmd.append('--host-memory-id-reuse=4,8');inputs={str(Path(row['input_dir'])/name):value for name,value in row['inputs'].items()};assert all(matrix.digest(p)==v for p,v in inputs.items())
 with(w/(label+'.log')).open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(out,row['platform'])if run.returncode==0 else({},'native compile failed')
 cases.append({'target':row['target'],'platform':row['platform'],'settings':{**row['settings'],'host_id_reuse':{'idBits':4,'maxFlight':8}},'source_receipt':str(p),'source_receipt_sha256':matrix.digest(p),'frontend_sha256':row['frontend_sha256'],'input_sha256':inputs,'command':cmd,'returncode':run.returncode,'products':products,'error':error});matrix.write_json(w/'instrumented-replays.json',{'compiler':compiler,'cases':cases,'all_invocations_finished':len(cases)==2});print('Actual instrumented ID reuse',row['platform'],run.returncode,error,flush=True)
