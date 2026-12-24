from pathlib import Path
import hashlib,json,os,subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent/'bad-gate'
out.mkdir(exist_ok=False)
base=out.parent/'core-rtl-v2/a32-p10-llc1'
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
original=(base/'tb.sv').read_text()
assert original.count('.targetFire(targetFire)')==1
mutant=out/'tb.sv';mutant.write_text(original.replace('.targetFire(targetFire)',".targetFire(1'b1)"))
inputs={str(p):digest(p) for p in [base/'tb.sv',base/'native.sv',base/'source.v',mutant]}
tool=root/'.conda-env/bin/verilator'
command=[str(tool),'--binary','--timing','--assert','-Wno-fatal','--top-module','tb','--Mdir',str(out/'obj'),'-j','2',str(mutant),str(base/'native.sv'),str(base/'source.v')]
env=dict(os.environ);env['PATH']=str(tool.parent)+':'+env.get('PATH','')
with (out/'build.log').open('w') as log:run=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
assert run.returncode==0,(out/'build.log').read_text()[-5000:]
run=subprocess.run([str(out/'obj/Vtb')],env=env,capture_output=True,text=True)
(out/'run.log').write_text(run.stdout+run.stderr)
assert run.returncode!=0 and 'field=targetCycle' in run.stdout,run.stdout+run.stderr
assert all(digest(p)==h for p,h in inputs.items())
record={'status':'passed','mutation':'Only native targetFire tied high; original source and stimulus unchanged.',
 'build_command':command,'returncode':run.returncode,'diagnostic':run.stdout+run.stderr,
 'input_sha256':inputs,'scope':'Checks comparison detects missing native clock enable; no new passing timing cycles credited.'}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print('Bad native clock-enable mutation rejected by original/native targetCycle comparison',flush=True)
