from pathlib import Path
import hashlib,json,subprocess,sys,zipfile
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from frontend_overlay import overlay
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
base=root/'.local/config-matrix/standalone-llc-frontend-20261122/frontend.jar'
helper=root/'automation/config_matrix/reference/UnitTestFireSimHarness.scala'
sources=sorted((root/'generators/rocket-chip/src/main/scala/unittest').glob('*.scala'))+sorted((root/'generators/chipyard/src/main/scala/unittest').glob('*.scala'))
pins={str(p):D(p) for p in [base,helper,root/'.classpath_cache/firechip.jar',root/'.local/goldengate-circt-tests/goldengate-print-binding-test',Path(__file__)]+sources}
assert pins[str(base)]=='cf503ae6975a8938d89dab513023c288515da66100924cc5707c9012e7c7448e'
for p in sources+[helper]:
 q=out/'source-snapshot'/p.relative_to(root);q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(p.read_bytes())
original=json.loads((root/'.local/config-matrix/library-rocket-adapter/v2/attempt0/compile-command.json').read_text())['command'];prefix=original[:original.index('-d')];prefix[prefix.index('-classpath')+1]=str(base)
record={'input_sha256':pins,'commands':[],'all_invocations_finished':False}
for name,inputs in [('current-source',sources),('bridge',[helper])]:
 classes=out/name;classes.mkdir();cmd=prefix+['-d',str(classes)]+list(map(str,inputs));print('Unit-test source compilation starting',name,flush=True)
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 record['commands'].append({'name':name,'command':cmd,'returncode':r.returncode})
 assert all(D(p)==h for p,h in pins.items())
 if r.returncode:
  (out/'build-result.json').write_text(json.dumps(record,indent=2)+'\n');raise SystemExit(r.returncode)
 if name=='current-source':
  with zipfile.ZipFile(base) as jar:matches={str(p.relative_to(classes)):p.read_bytes()==jar.read(str(p.relative_to(classes))) for p in classes.rglob('*.class')}
  record['current_source_class_matches']=matches;record['current_source_classes']=len(matches);record['current_source_byte_identical_classes']=sum(matches.values())
  (out/'source-class-check.json').write_text(json.dumps(record,indent=2)+'\n')
  assert all(matches.values()),'Current original unit-test source differs from parent frontend; review before continuing'
record.update(returncode=0,all_invocations_finished=True,inputs_unchanged=all(D(p)==h for p,h in pins.items()))
(out/'build-result.json').write_text(json.dumps(record,indent=2)+'\n')
overlay(base,out/'bridge',out/'frontend.jar',out/'frontend-build.json')
print('Source-original standalone UnitTest FireSim frontend built',record['current_source_classes'],'original classes byte-identical',flush=True)
