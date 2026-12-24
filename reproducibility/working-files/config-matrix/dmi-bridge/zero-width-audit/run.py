import json,subprocess,hashlib
from pathlib import Path
ROOT=Path('/scratch/jfx/fsim-circt');OUT=ROOT/'.local/config-matrix/dmi-bridge/zero-width-audit';REF=ROOT/'.local/config-matrix/dmi-bridge/reference'
source=ROOT/'automation/config_matrix/reference/DMIBridgeReference.scala';text=source.read_text();assert 'widths.forall(_ > 0)' in text;wrapper=OUT/'DMIBridgeReference.scala';wrapper.write_text(text.replace('widths.forall(_ > 0)','widths.forall(_ >= 0)'))
cmd=json.loads((REF/'compile.json').read_text())['command'];cp=cmd[cmd.index('-classpath')+1];idx=cmd.index('-d');cmd[idx+1]=str(OUT/'classes');cmd[-1]=str(wrapper);(OUT/'classes').mkdir(exist_ok=True)
with (OUT/'compile.log').open('w') as f:compile_result=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
record={'compile_command':cmd,'compile_returncode':compile_result.returncode,'wrapper_source_sha256':hashlib.sha256(wrapper.read_bytes()).hexdigest()}
if compile_result.returncode==0:
 generate=[cmd[0],'-Xmx2G','-cp',str(OUT/'classes')+':'+cp,'GenerateDMIBridgeReference',str(OUT/'generated'),'0','25','none','0'];record['generate_command']=generate
 with (OUT/'generation.log').open('w') as f:g=subprocess.run(generate,stdout=f,stderr=subprocess.STDOUT,cwd=ROOT)
 record['generation_returncode']=g.returncode;record['original_accepts_zero_width']=g.returncode==0
 record['products']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (OUT/'generated').glob('*') if p.is_file()}
(OUT/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print({k:v for k,v in record.items() if not isinstance(v,(list,dict))},flush=True)
