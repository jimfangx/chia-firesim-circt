from pathlib import Path
import hashlib,json,re,subprocess,fcntl,os,time,sys
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text());inventory=base/'constellation-inventory-v2-20261122/inventory.json';manifest=load(inventory);frontend=Path(manifest['frontend']);assert D(frontend)==manifest['frontend_sha256'];fresh=base/'constellation-source-config-check-20261122/verification.json';freshness=load(fresh);assert freshness['returncode']==0 and freshness['inputs_unchanged'] and freshness['compiled_classes']==freshness['byte_identical_classes']==528;assert all(D(p)==h for p,h in freshness['input_sha256'].items());locations=re.compile(r' @\[[^\]]*\]');module_re=re.compile(r'^  (?:module|extmodule)\s+(\w+)\s*:');instance_re=re.compile(r'^\s+inst (\S+) of (\S+)')
def collect(path):
 modules={};current=None
 for raw in path.read_text().splitlines(keepends=True):
  line=locations.sub('',raw);m=module_re.match(line)
  if m:current=m[1];assert current not in modules;modules[current]={'lines':[],'instances':[]}
  if current:
   modules[current]['lines'].append(line);m=instance_re.match(line)
   if m:modules[current]['instances'].append(m[2])
 return modules
def reachable(modules,name):
 result=set();queue=[name]
 while queue:
  n=queue.pop();assert n in modules
  if n in result:continue
  result.add(n);queue.extend(modules[n]['instances'])
 return result
targets={}
for dirname in ['constellation-target-baseline-20261122','constellation-platform-baseline-20261122']:
 for f in (base/dirname).glob('rows/*/result.json'):
  r=load(f)
  if r['platform']=='f2':assert r['status']=='compiled';assert r['target'] not in targets;targets[r['target']]=r
assert len(targets)==104
pins={str(p):D(p) for p in [Path(__file__),inventory,frontend,fresh,root/'automation/config_matrix/matrix.py']};record={'status':'running','input_sha256':pins,'targets':[],'planned_targets':51,'already_exactly_verified_targets':52,'separate_equivalence_gap':'constellation.test.TestConfig31','scope':'Elaborate the remaining51 original standalone Constellation targets;52 have separate exact proofs and TestConfig31 has an unresolved OR-reduction ordering equivalence check with the original source harness and same execution frontend/config. Compare every reachable original definition against the actual FireSim matrix input, removing source locations only; validate unchanged success signal wiring and exact standard bridge constructors. No topology, traffic, assertions, counters, queue sizing, arbitration or source body substitutions. Native/SDK products remain separate1040 audit. No runtime equivalence or parameterized fragment claim.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());matrix.write_json(out/'verification.json',record)
save();env=dict(os.environ);env['RISCV']=str(root/'.conda-env/riscv-tools');env['PATH']=str(root/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
skip=['constellation.test.AXI4TestConfig00', 'constellation.test.AXI4TestConfig01', 'constellation.test.AXI4TestConfig02', 'constellation.test.AXI4TestConfig03', 'constellation.test.TLTestConfig00', 'constellation.test.TLTestConfig01', 'constellation.test.TLTestConfig02', 'constellation.test.TLTestConfig03', 'constellation.test.TLTestConfig04', 'constellation.test.TLTestConfig05', 'constellation.test.TLTestConfig06', 'constellation.test.TLTestConfigBiRingCL', 'constellation.test.TLTestConfigBiRingGD', 'constellation.test.TLTestConfigBypassCL', 'constellation.test.TLTestConfigBypassGD', 'constellation.test.TLTestConfigCrossbarCL', 'constellation.test.TLTestConfigCrossbarGD', 'constellation.test.TLTestConfigMeshCL', 'constellation.test.TLTestConfigMeshGD', 'constellation.test.TLTestConfigUniRingCL', 'constellation.test.TLTestConfigUniRingGD', 'constellation.test.TestConfig00', 'constellation.test.TestConfig01', 'constellation.test.TestConfig02', 'constellation.test.TestConfig03', 'constellation.test.TestConfig04', 'constellation.test.TestConfig05', 'constellation.test.TestConfig06', 'constellation.test.TestConfig07', 'constellation.test.TestConfig08', 'constellation.test.TestConfig09', 'constellation.test.TestConfig10', 'constellation.test.TestConfig11', 'constellation.test.TestConfig12', 'constellation.test.TestConfig13', 'constellation.test.TestConfig14', 'constellation.test.TestConfig15', 'constellation.test.TestConfig16', 'constellation.test.TestConfig17', 'constellation.test.TestConfig18', 'constellation.test.TestConfig19', 'constellation.test.TestConfig20', 'constellation.test.TestConfig21', 'constellation.test.TestConfig22', 'constellation.test.TestConfig23', 'constellation.test.TestConfig24', 'constellation.test.TestConfig25', 'constellation.test.TestConfig26', 'constellation.test.TestConfig27', 'constellation.test.TestConfig28', 'constellation.test.TestConfig29', 'constellation.test.TestConfig30', 'constellation.test.TestConfig31']
for target,r in sorted(targets.items()):
 if target in skip:continue
 original=('AXI4TestHarness' if '.AXI4Test' in target else 'TLTestHarness' if '.TLTest' in target else 'TestHarness');adapted=Path(r['input_dir']);dest=out/target.rsplit('.',1)[-1];dest.mkdir();command=[manifest['java'],'-Xmx8G','-cp',str(frontend),'chipyard.Generator','--target-dir',str(dest),'--name','FireSim','--top-module','constellation.test.'+original,'--configs',target];start=time.monotonic();matrix.write_json(dest/'start.json',{'command':command,'target':target,'frontend_sha256':D(frontend)})
 with (base/'frontend.lock').open('w') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  with (dest/'stdout.log').open('w') as stdout,(dest/'stderr.log').open('w') as stderr:run=subprocess.run(command,cwd=root,env=env,stdout=stdout,stderr=stderr)
 assert run.returncode==0,(target,(dest/'stderr.log').read_text()[-3000:]);a,b=collect(dest/'FireSim.fir'),collect(adapted/'FireSim.fir');ra,rb=reachable(a,original),reachable(b,original);assert ra==rb,(target,'changed reachability');mismatches=[n for n in ra if a[n]!=b[n]];assert not mismatches,(target,mismatches)
 lines={locations.sub('',l).strip() for l in (adapted/'FireSim.fir').read_text().splitlines()};expected=['inst dut of '+original,'connect dut.clock, clockBridge.clocks[0]','connect dut.reset, resetBridge.reset','connect bridge.success, dut.io.success','connect bridge.clock, clockBridge.clocks[0]','connect resetBridge.clock, clockBridge.clocks[0]'];assert set(expected)<=lines
 widgets=[a for a in load(adapted/'FireSim.anno.json') if 'widgetClass' in a];assert sorted(a['widgetClass'] for a in widgets)==sorted(['midas.widgets.ClockBridgeModule','midas.widgets.ResetPulseBridgeModule','midas.widgets.PeekPokeBridgeModule','firechip.goldengateimplementations.GroundTestBridgeModule']);clock=next(a for a in widgets if a['widgetClass']=='midas.widgets.ClockBridgeModule');assert clock['widgetConstructorKey']['clocks']==[{'name':'base','multiplier':1,'divisor':1}]
 receipt={'status':'passed_all_reachable_original_target_definitions_unchanged','target':target,'original_harness':original,'command':command,'returncode':run.returncode,'seconds':round(time.monotonic()-start,3),'identical_reachable_definitions':len(ra),'original_assert_statements_retained':sum(sum('assert(' in l.replace(' ','') for l in a[n]['lines']) for n in ra),'module_sha256':{n:hashlib.sha256(''.join(a[n]['lines']).encode()).hexdigest() for n in sorted(ra)},'input_sha256':{str(p):D(p) for p in [frontend,dest/'FireSim.fir',dest/'FireSim.anno.json',adapted/'FireSim.fir',adapted/'FireSim.anno.json']},'source_harness_connections':expected,'full_matrix_complete':False};matrix.write_json(dest/'verification.json',receipt);record['targets'].append({'target':target,'verification':str(dest/'verification.json'),'verification_sha256':D(dest/'verification.json'),'identical_reachable_definitions':len(ra)});save();print('Original complete target fidelity passed',target,len(ra),'completed',len(record['targets']),'of51',flush=True)
record.update(status='passed_remaining51_original_target_hardware_fidelity',all_invocations_finished=True);save()
