from pathlib import Path
import json,subprocess,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
compiler=json.loads((w/'component/attempt2-success/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256'];cases=[]
for path in sorted((r/'.local/config-matrix/library-rocket-native-v2-20261120').glob('rows/*/result.json')):
 row=json.loads(path.read_text());platform=row['platform'];cmd=row['command'].copy();cmd[0]=compiler['path'];out=w/('library-default-'+platform);cmd[cmd.index('--output-dir')+1]=str(out);inputs={str(Path(row['input_dir'])/name):h for name,h in row['inputs'].items()};assert all(matrix.digest(p)==h for p,h in inputs.items())
 with(w/('library-default-'+platform+'.log')).open('w')as log:run=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 text=(w/('library-default-'+platform+'.log')).read_text();products,error=matrix.complete_files(out,platform)if run.returncode==0 else({},'native compile failed');cases.append({'platform':platform,'target':row['target'],'source_receipt':str(path),'source_receipt_sha256':matrix.digest(path),'input_sha256':inputs,'command':cmd,'returncode':run.returncode,'products':products,'error':error,'bridge_loopback_stage_passed':'direct CIRCT bridge loopback paths'in text,'log_tail':text[-2000:]});matrix.write_json(w/'library-replays.json',{'compiler':compiler,'cases':cases});print('Library native replay',platform,run.returncode,flush=True)
 if run.returncode:print(text[-1000:],flush=True)
