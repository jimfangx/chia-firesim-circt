from pathlib import Path
import hashlib,json,shutil,subprocess,zipfile
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
def D(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
base=root/'.local/config-matrix/unittest-frontend-20261122/frontend.jar'
command_file=root/'.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json'
sources=sorted((root/'generators/testchipip/src/main/scala/test').glob('*.scala'))+[root/'generators/radiance/src/main/scala/radiance/unittest/Configs.scala']
assert len(sources)==4
cmd=json.loads(command_file.read_text())['command'];cmd=cmd[:cmd.index('-d')];cmd[cmd.index('-classpath')+1]=str(base)
classes=out/'classes';classes.mkdir();cmd+=['-d',str(classes)]+list(map(str,sources))
inputs={str(p):D(p) for p in sources+[Path(__file__),base,command_file,root/'.classpath_cache/firechip.jar',root/'.local/goldengate-circt-tests/goldengate-print-binding-test']}
for p in sources:
 q=out/'source-snapshot'/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
print('Additional original unit source class comparison starting',flush=True)
with (out/'scalac.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record={'command':cmd,'returncode':r.returncode,'all_invocations_finished':True,'input_sha256':inputs,'inputs_unchanged':all(D(p)==h for p,h in inputs.items()),'scope':'Recompile originalTestChip and Radiance unit-test source declarations/hardware in isolation for byte comparison only. No frontend overlay, original source edits, workload/clock/duration reductions or native support claims. Detailed clock/DPI and paired target-fidelity assessments remain pending.','full_matrix_complete':False}
if not r.returncode:
 with zipfile.ZipFile(base) as jar:
  matches={str(p.relative_to(classes)):p.read_bytes()==jar.read(str(p.relative_to(classes))) for p in classes.rglob('*.class')}
 record.update(class_matches=matches,compiled_classes=len(matches),byte_identical_classes=sum(matches.values()))
 record['status']='passed' if matches and all(matches.values()) else 'source_byte_mismatch'
else:record['status']='source_compile_failed'
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Additional original unit source check terminal',record['status'],record.get('byte_identical_classes'),record.get('compiled_classes'),flush=True)
