from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from frontend_overlay import overlay
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=root/'.local/config-matrix/standalone-bringup-frontend-20261120/frontend.jar'
source=root/'automation/config_matrix/reference/ConstellationFireSimHarness.scala'
inputs={str(p):sha(p)for p in [base,source,root/'.classpath_cache/firechip.jar',root/'.local/goldengate-circt-tests/goldengate-print-binding-test']}
inputs.update({str(p):sha(p) for p in (root/'generators/constellation').rglob('*.scala')}); snapshot=out/'source-snapshot';snapshot.mkdir();(snapshot/source.name).write_bytes(source.read_bytes())
original=json.load(open(root/'.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json'))['command'];cmd=original[:original.index('-d')]
classes=out/'classes';classes.mkdir();cmd[cmd.index('-classpath')+1]=str(base);cmd+=['-d',str(classes),str(source)]
with (out/'compile.log').open('w')as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record={'command':cmd,'input_sha256':inputs,'returncode':r.returncode,'inputs_unchanged':all(sha(p)==h for p,h in inputs.items())}
(out/'build-result.json').write_text(json.dumps(record,indent=2)+'\n')
assert r.returncode==0,(out/'compile.log').read_text()
assert record['inputs_unchanged']
overlay(base,classes,out/'frontend.jar',out/'frontend-build.json')
print('Constellation FireSim harness built',flush=True)
