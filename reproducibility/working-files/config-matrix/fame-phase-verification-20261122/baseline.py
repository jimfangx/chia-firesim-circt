from pathlib import Path
import json,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
prior=root/'.local/config-matrix/control-id-reuse-matrix-20261122'
p=next(p for p in prior.glob('rows/*/result.json') if (lambda r:r['status']=='compiled' and r['target'].endswith('.QuadChannelBenchmarkConfig') and r['platform']=='vcu118')(json.loads(p.read_text())))
source=json.loads(p.read_text());compiler=json.loads((root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
cmd=source['command'].copy();cmd[0]=compiler['path'];candidate=out/'before';assert not candidate.exists();cmd[cmd.index('--output-dir')+1]=str(candidate)
pins={str(f):matrix.digest(f) for f in [Path(__file__),p,Path(compiler['path'])]+[Path(source['input_dir'])/n for n in source['inputs']]}
print('Whole-target baseline timing starting',source['target'],flush=True);start=time.monotonic()
with (out/'before.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
seconds=round(time.monotonic()-start,3);products,error=matrix.complete_files(candidate,source['platform']) if not r.returncode else ({},'native failed')
record={'command':cmd,'target':source['target'],'platform':source['platform'],'compiler':compiler,'returncode':r.returncode,'seconds':seconds,'products':products,'output_error':error,'source_receipt':str(p),'input_sha256':pins,'inputs_unchanged':all(matrix.digest(p)==h for p,h in pins.items()),'scope':'Exact original QuadChannelBenchmarkConfig, VCU118 control16 and IDreuse2,7, full native compilation timing before phase-level verifier change. No target/profile/channel removal; actual fixed-depth10c98 baseline frozen.','full_matrix_complete':False}
matrix.write_json(out/'before-result.json',record);print('Whole-target timing baseline terminal',r.returncode,seconds,error,flush=True)
