from pathlib import Path
import json,hashlib,subprocess,sys
ROOT=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
compiler=json.loads((w/'compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
rows=[];names=['chipyard.MultiUART2RocketConfig','chipyard.MultiUART4RocketConfig','chipyard.MultiSimSymmetricChipletRocketConfig','chipyard.MultiSimMultiLinkSymmetricChipletRocketConfig']
for name in names:
 matches=[]
 for p in(ROOT/'.local/config-matrix/vitis-current-baseline-20261120').glob('rows/*/result.json'):
  row=json.loads(p.read_text())
  if row['target']==name:matches.append((p,row))
 assert len(matches)==1
 p,row=matches[0];command=row['command'].copy();command[0]=compiler['path'];out=w/name.split('.')[-1];command[command.index('--output-dir')+1]=str(out)
 inputs={command[1]:matrix.digest(command[1]),command[command.index('--annotation-file')+1]:matrix.digest(command[command.index('--annotation-file')+1])}
 with(w/(name.split('.')[-1]+'.log')).open('w')as log:run=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(out,'vitis')if run.returncode==0 else ({},'native compile failed')
 rows.append({'target':name,'platform':'vitis','source_receipt':str(p),'source_receipt_sha256':matrix.digest(p),'input_sha256':inputs,'command':command,'returncode':run.returncode,'products':products,'error':error})
 matrix.write_json(w/'target-replays.json',{'compiler_sha256':compiler['sha256'],'frontend_sha256':row.get('frontend_sha256'),'cases':rows})
 print('Vitis multi-UART replay',name,run.returncode,error,flush=True)
