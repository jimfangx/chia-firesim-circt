from pathlib import Path
import hashlib,json,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from frontend_overlay import overlay
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=root/'.local/config-matrix/constellation-frontend-v2-20261122/frontend.jar'
sources=[root/'generators/constellation/src/main/scala/test/Configs.scala',root/'generators/constellation/src/main/scala/test/CustomConfigs.scala']; source=sources[0]
inputs={str(p):sha(p)for p in [base,source,root/'.classpath_cache/firechip.jar',root/'.local/goldengate-circt-tests/goldengate-print-binding-test']}
inputs.update({str(p):sha(p) for p in (root/'generators/constellation').rglob('*.scala')}); snapshot=out/'source-snapshot';snapshot.mkdir();[(snapshot/p.name).write_bytes(p.read_bytes()) for p in sources]
original=json.load(open(root/'.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json'))['command'];cmd=original[:original.index('-d')]
classes=out/'classes';classes.mkdir();cmd[cmd.index('-classpath')+1]=str(base);cmd+=['-d',str(classes)]+[str(p) for p in sources]
with (out/'compile.log').open('w')as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record={'command':cmd,'input_sha256':inputs,'returncode':r.returncode,'inputs_unchanged':all(sha(p)==h for p,h in inputs.items())}
(out/'build-result.json').write_text(json.dumps(record,indent=2)+'\n')
assert r.returncode==0,(out/'compile.log').read_text()
assert record['inputs_unchanged']
import zipfile
with zipfile.ZipFile(base) as jar:
 matches={str(p.relative_to(classes)):jar.read(str(p.relative_to(classes)))==p.read_bytes() for p in classes.rglob('*.class')}
record.update(compiled_classes=len(matches),byte_identical_classes=sum(matches.values()),class_matches=matches)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print('Current source NoC configs:',len(matches),'compiled classes;',sum(matches.values()),'byte identical to executed frontend',flush=True)
