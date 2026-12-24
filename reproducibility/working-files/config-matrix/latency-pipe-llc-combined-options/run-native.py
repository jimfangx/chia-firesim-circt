from pathlib import Path
from datetime import datetime,timezone
import collections,hashlib,json,re,shlex,shutil,subprocess,sys,time
from types import SimpleNamespace

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
digest=matrix.digest
build=json.loads((out/'build-result.json').read_text());assert build['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved']
binary=root/'.local/goldengate-circt-tests/goldengate-circt'
compiler={'path':str(out/('goldengate-circt-'+digest(binary))),'sha256':digest(binary)}
if Path(compiler['path']).exists():assert digest(compiler['path'])==compiler['sha256']
else:shutil.copy2(binary,compiler['path'])
matrix.write_json(out/'compiler.json',compiler)
platforms=json.loads((out.parent/'library-rocket-inventory-v2-20261120/inventory.json').read_text())['platforms']
rocc=root/'.local/config-matrix/library-rocket-feature-probes-20261120/inputs/d6cab891897185a79b48b24c89d8917d109200256ba9fc46a5387fa50992e5c9'
old=json.loads((out.parent/'fased-optional-edge/regression-results.json').read_text())
rocket=Path(next(c for c in old['cases']if c['target']=='chipyard.RocketConfig')['command'][1]).parent
feature=Path(next(c for c in old['cases']if 'FeatureChecks' in c['target'])['command'][1]).parent
quad_rows=[(p,json.loads(p.read_text()))for p in (out.parent/'host-id-reuse-platforms-20261120').glob('rows/*/result.json')]
quad_receipt,quad=next((p,c)for p,c in quad_rows if c['target']=='chipyard.QuadChannelRocketConfig' and c['platform']=='vcu118')
plans=[]
def add(name,target,source,platform,options='',extra=()):
 plans.append({'name':name,'target':target,'source':str(source),'platform':platform,
  'profile':'LBP32R32WLLC4MB_'+(options+'_' if options else '')+platforms[platform],'extra':list(extra)})
# First two calls expose production attachment and the separate Vitis path.
for p in ['f2','vitis']:add('rocc-'+p,'freechips.rocketchip.system.RoccExampleConfig',rocc,p)
for p in ['f2','vitis']:
 for counter in ['', 'WithAutoCounter','WithAutoCounterPrintf']:
  for assertions in ['', 'WithSynthAsserts']:
   options='_'.join(x for x in [counter,assertions]if x)
   if options:add('rocc-'+p+'-'+options,'freechips.rocketchip.system.RoccExampleConfig',rocc,p,options)
for p in platforms:
 if p not in ['f2','vitis']:add('rocc-'+p,'freechips.rocketchip.system.RoccExampleConfig',rocc,p)
for p in ['f2','vitis','vcu118']:
 add('quad-'+p,'chipyard.QuadChannelRocketConfig',Path(quad['input_dir']),p,
     extra=['--host-memory-id-reuse=2,7'] if p=='vcu118' else [])
for p in ['f2','vitis']:
 add('feature-'+p,'chipyard.BoomV3TraceGenConfig__FeatureChecks',feature,p,'WithAutoCounter_WithSynthAsserts')
add('rocket-u250','chipyard.RocketConfig',rocket,'u250')
assert len(plans)==26

base_plans=[p for p in plans if p['name'].startswith('feature-')]
plans=[]
for p in base_plans:
 for counter,depth in [('WithAutoCounter',1024),('WithAutoCounterPrintf',16384)]:
  options=counter+'_WithSynthAsserts_WithPrintfSynthesis_WithMultiCycleRamModels_WithModelMultiThreading_WithAutoILA_ILADepth'+str(depth)
  plans.append({**p,'name':p['name']+'-combined-'+str(depth), 'profile':'LBP32R32WLLC4MB_'+options+'_'+platforms[p['platform']]})
assert len(plans)==4

record={'compiler':compiler,'planned_cases':len(plans),'cases':[],'all_invocations_finished':False,
 'scope':'Exact original source target/harness products. Original RoCC all-platform baseline+counter/assertion crossbar; QuadChannel models including VCU118 reuse; actually instrumented trace-generator controls; Rocket control. Full requested matrix remains incomplete.',
 'full_matrix_complete':False,'started_utc':datetime.now(timezone.utc).isoformat()}
constructors=lambda xs:collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True)for a in xs if 'widgetClass'in a)
schema_path=out.parent/'latency-pipe-llc-gap/rtl-reference-v2/programming-a32-p10-llc1/catalogue.json'
schema=json.loads(schema_path.read_text());assert len(schema)==29
matrix.write_json(out/'native-results.json',record)
for plan in plans:
 source=Path(plan['source']);directory=out/('native-'+plan['name']);resumed=directory.exists()
 if resumed:
  assert plan['name']=='rocc-f2'
  prior_products,prior_error=matrix.complete_files(directory,plan['platform']);assert prior_products and not prior_error
  assert (out/(plan['name']+'.log')).read_text().endswith('FireSim-generated.sv\n')
 input_hashes={str(source/n):digest(source/n)for n in ['FireSim.fir','FireSim.anno.json']}
 source_annotations=json.loads((source/'FireSim.anno.json').read_text())
 command=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),
  '--output-dir',str(directory),'--compile-baseline','--platform-config',plan['profile'],
  '--nic-mode=normal','--output-filename-base','FireSim-generated']+plan['extra']
 start=time.monotonic()
 if resumed:run=SimpleNamespace(returncode=0)
 else:
  with (out/(plan['name']+'.log')).open('w')as log:run=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(directory,plan['platform'])if run.returncode==0 else({},'native compile failed')
 case={**plan,'command':command,'returncode':run.returncode,'products':products,'error':error,
  'input_sha256':input_hashes,'seconds':round(time.monotonic()-start,3)}
 if resumed:case['completed_native_invocation_reused_from_attempt0']=True
 matrix.write_json(out/('execution-'+plan['name']+'.json'),case)
 assert all(digest(p)==h for p,h in input_hashes.items())
 if run.returncode or error:
  case.update(status='compile_failed',diagnostic=(out/(plan['name']+'.log')).read_text()[-6000:])
 else:
  annotations=json.loads((directory/'post-bridge-extraction-all.json').read_text())
  assert not(constructors(source_annotations)-constructors(annotations))
  case['original_bridge_constructors_retained']=True
  keys=[a['widgetConstructorKey']for a in source_annotations if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel']
  text=(directory/'FireSim-generated.sv').read_text();header=(directory/'FireSim-generated.const.h').read_text()
  timing=re.findall(r'^module (GGFASEDLatencyPipeTimingModel\w*)\(',text,re.M)
  assert len(timing)==len(keys)>0 and all('LLC'in n for n in timing)
  assert not re.search(r'^module GGFASED(?:FRFCFSController|FCFSController|DRAMBackend)',text,re.M)
  sections=re.findall(r'new FASEDMemoryTimingModel\((.*?)\n#endif',header,re.S);assert len(sections)==len(keys)
  for key,section in zip(keys,sections):
   pairs=re.findall(r'\{ std::string\("([^"]+)"\), (\d+)U \}',section);base=int(pairs[0][1])
   wanted=[(d['name'],str(base+d['offset']))for d in schema]
   wanted +=[(d['name'],str(base+d['offset']))for d in schema if d['properties']['writeable']]
   assert pairs==wanted,(plan['name'],pairs,wanted)
  case.update(native_timing_modules=timing,source_schema_sha256=digest(schema_path),register_words_per_model=29,source_register_addresses_match=True)
  banks=re.findall(r'^module GGFASEDFRFCFSMMIO(?:_\d+)?\(.*?^endmodule',text,re.M|re.S)
  assert len(banks)==len(keys)
  capacities=[min(32,key['axi4Edge']['maxFlight'])for key in keys]
  for cap,bank in zip(capacities,banks):
   for stem in ['read','write']:
    assert int(re.search(stem+r"MaxReqs_0 <= 32'h([0-9A-Fa-f]+);",bank)[1],16)==cap
  case['source_capped_capacities']=capacities
  if 'WithSynthAsserts'in plan['profile']:
   assert 'new synthesized_assertions_t('in header
   messages=[a['widgetConstructorKey']for a in json.loads((directory/'post-debug-synthesis-all.json').read_text()) if a.get('widgetClass')=='midas.widgets.AssertBridgeModule']
   case['synthesized_assertions']=sum(len(a['assertMessages'])for a in messages)
   if plan['target'].endswith('RoccExampleConfig'):assert case['synthesized_assertions']==4989
  if plan['name'].startswith('feature-'):
   assert 'feature_domain0_cycles'in header
   if 'WithAutoCounterPrintf'in plan['profile']:
    assert '[AutoCounter]'in header
    case['nonempty_printf_counter_driver']=True
   else:
    assert 'new autocounter_t('in header
    case['nonempty_csv_counter_driver']=True
   assert '[CIRCT_FEATURE]'in header and 'registry.add_widget(goldengate_print::make_print_bridge_'in header
   case['nonempty_target_printf_driver']=True
  if plan['target'].endswith('RoccExampleConfig'):
   inline=next(a for a in source_annotations if a.get('class')=='firrtl.transforms.BlackBoxInlineAnno'and a.get('name')=='RoccBlackBox.v')['text']
   emitted=(directory/'RoccBlackBox.v').read_text();assert emitted==inline or(inline.endswith('\n')and emitted==inline[:-1])
   case['original_rocc_rtl_retained']=True
  origins=json.loads((directory/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding']
  assert hashlib.sha256((directory/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
  case['memory_origins_bound_to_rtl']=True
  cpp=out/('sdk-'+plan['name']+'.cpp');cpp.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=cpp.with_suffix('.d')
  sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check',
   '-I'+str(directory),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),
   '-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(cpp)]
  check=subprocess.run(sdk,capture_output=True,text=True);cpp.with_suffix('.log').write_text(check.stdout+check.stderr)
  case.update(sdk_command=sdk,sdk_returncode=check.returncode,status='compiled'if check.returncode==0 else'sdk_failed')
  if check.returncode==0:
   deps=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);case['sdk_input_sha256']={str(Path(p).resolve()):digest(p)for p in deps}
 record['cases'].append(case);record['counts']=dict(collections.Counter(c['status']for c in record['cases']));matrix.write_json(out/'native-results.json',record)
 print('LatencyPipe+LLC full design',plan['name'],case['status'],flush=True)
 if case['status']!='compiled':
  print(case.get('diagnostic',check.stderr[-3000:]if 'check'in locals()else error),flush=True)
  break
record['all_invocations_finished']=len(record['cases'])==len(plans)
matrix.write_json(out/'native-results.json',record)
