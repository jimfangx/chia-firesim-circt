from pathlib import Path
import argparse,collections,itertools,json,re,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
from verify_blackboxes import audit
from unit_test_observers import LABEL
D=matrix.digest
parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['first-ecc24','all-functional360'],required=True);args=parser.parse_args()
launch=json.loads((out/'launch.json').read_text());phase=next(p for p in launch['phases'] if p['name']==args.phase);assert phase['native_returncode']==phase['sdk_returncode']==0
sf=out/('summary-'+args.phase+'.json');kf=out/('sdk-'+args.phase+'.json');summary=json.loads(sf.read_text());sdk=json.loads(kf.read_text());expected_count=24 if args.phase=='first-ecc24' else 360
assert summary['counts']=={'compiled':expected_count} and summary['selection_complete'] and sdk['status']=='passed' and sdk['verified_rows']==expected_count
inventory=root/'.local/config-matrix/unit-observer-inventory-20261122/inventory.json';manifest=json.loads(inventory.read_text());targets={t['name']:t for t in manifest['targets']}
expected={(t,p,c,a,b) for t,p,c,a,b in itertools.product(summary['targets'],['f2','vitis'],['','WithAutoCounter','WithAutoCounterPrintf'],['','WithSynthAsserts'],['','WithPrintfSynthesis'])};assert len(expected)==expected_count
pins={str(p):D(p) for p in [Path(__file__),sf,kf,inventory,root/'automation/config_matrix/verify_blackboxes.py',root/'automation/config_matrix/hardware_fidelity.py',root/'automation/config_matrix/unit_test_observers.py']}
source_cache={};seen=set();rows=[];activation=collections.Counter()
for p in sorted(out.glob('rows/*/result.json')):
 r=json.loads(p.read_text());s=r['settings'];key=r['target'],r['platform'],s['counter'],s['asserts'],s['prints']
 if key not in expected:continue
 assert key not in seen;seen.add(key);assert r['status']=='compiled' and r['returncode']==0 and r['compiler_sha256']==launch['compiler']['sha256'] and r['frontend_sha256']==manifest['frontend_sha256']
 src=Path(r['input_dir']);assert all(D(src/n)==h for n,h in r['inputs'].items());candidate=p.parent/'candidate';assert all(D(candidate/n)==h for n,h in r['products'].items())
 runtime=out/'sdk'/r['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p) and all(D(f)==h for f,h in check['input_sha256'].items())
 if str(src) not in source_cache:
  inputfile=src/'result.json';inputrecord=json.loads(inputfile.read_text());ref=inputrecord['source_observers'];of=Path(ref['path']);assert D(of)==ref['sha256'];observer=json.loads(of.read_text());assert observer['status']=='passed' and observer['module_definitions_byte_identical'] and observer['new_source_printf_selections']>0
  source_import=observer['source_import'];assert source_import['returncode']==0 and D(source_import['command'][0])==source_import['compiler_sha256'] and all(D(f)==h for f,h in source_import['input_sha256'].items()) and D(src/'observer-source-import/input.mlir')==source_import['input_mlir_sha256']
  current=(src/'FireSim.fir').read_bytes();start=re.search(rb'(?m)^  (?:module|extmodule)\s+',current);assert start and __import__('hashlib').sha256(current[start.start():]).hexdigest()==observer['module_definitions_sha256']
  target=targets[r['target']];original=Path(target['original_harness_fir']);assert D(original)==target['original_harness_fir_sha256'];fidelity=compare(original,src/'FireSim.fir','TestHarness');assert fidelity['status']=='passed'
  # This earlier fidelity stage ran before annotation mirrors were updated.
  # Resolve its recorded bytes through the immutable import-input snapshot;
  # do not pretend the later annotated path still has its earlier whole hash.
  pre_ref=inputrecord['original_harness_fidelity'];pre_file=Path(pre_ref['path']);assert D(pre_file)==pre_ref['sha256'];pre=json.loads(pre_file.read_text());assert pre['status']=='passed'
  pre_sha=pre['input_sha256'][str((src/'FireSim.fir').resolve())];snapshot=src/'observer-source-import-input/FireSim.fir';assert pre_sha==D(snapshot)==observer['original_fir_sha256']
  if 'original_workload_fir' in target:
   wf=Path(inputrecord['original_workload_freeze']['path']);assert D(wf)==inputrecord['original_workload_freeze']['sha256'];workload=json.loads(wf.read_text());assert workload['status']=='passed' and workload['original_workload_table_entries_preserved']==256 and all(D(f)==h for f,h in workload['input_sha256'].items()) and D(workload['output'])==workload['output_sha256'] and workload['output_sha256']==observer['original_fir_sha256'];pins[str(wf)]=D(wf)
  source_cache[str(src)]={'observer':observer,'fidelity':fidelity,'snapshot':str(snapshot),'pre_observer_fidelity_input_sha256':pre_sha}
  for f in [inputfile,of,pre_file,original,snapshot]:pins[str(f)]=D(f)
 source=source_cache[str(src)];observer=source['observer']
 debugfile=candidate/'post-debug-synthesis-all.json';debug=json.loads(debugfile.read_text());bridges=[a for a in debug if 'widgetClass' in a]
 csv=[a for a in bridges if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule'];prints=[a for a in bridges if a['widgetClass']=='midas.widgets.PrintBridgeModule'];asserts=[a for a in bridges if a['widgetClass']=='midas.widgets.AssertBridgeModule']
 expect_csv=s['counter']=='WithAutoCounter';expect_print=bool(s['prints']) or s['counter']=='WithAutoCounterPrintf';expect_assert=bool(s['asserts'])
 assert bool(csv)==expect_csv and bool(prints)==expect_print and bool(asserts)==expect_assert
 event_count=0
 if csv:
  events=[e for a in csv for e in a['widgetConstructorKey']['eventMetadata'] if LABEL in e['label']];assert len(events)==1 and events[0]['width']==1 and events[0]['opType']['class']=='midas.targetutils.PerfCounterOps$Accumulate$';event_count=1;activation['nonempty_csv_counter_cells']+=1
 formats=[q['format'] for a in prints for q in a['widgetConstructorKey']['printPorts']];assert not prints or formats
 if expect_print:
  assert any(LABEL not in f for f in formats),'original prints missing';activation['nonempty_source_printf_cells']+=1
 if s['counter']=='WithAutoCounterPrintf':
  assert any(LABEL in f for f in formats),'counter printf missing';activation['nonempty_counter_printf_cells']+=1
 assertion_count=sum(len(a['widgetConstructorKey']['assertMessages']) for a in asserts)
 if expect_assert:assert assertion_count>0;activation['nonempty_assertion_cells']+=1
 groundfile=candidate/'post-bridge-clocks-all.json';ground=[a for a in json.loads(groundfile.read_text()) if 'GroundTestBridgeModule' in a.get('widgetClass','')];assert len(ground)==1 and ground[0]['clockInfo']=={'divisor':1,'multiplier':1,'name':'base'} and ground[0]['channelMapping']=={'success':'bridge_success'}
 resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 for f in [p,runtime,debugfile,groundfile]:pins[str(f)]=D(f)
 rows.append({'target':r['target'],'platform':r['platform'],'settings':s,'row_id':r['row_id'],'original_harness_definitions':source['fidelity']['identical_reachable_definitions'],'ordinary_source_printf_definition_targets':len(observer['selected_imported_printf_targets']),'original_import_assertion_definition_ops':observer['imported_source_assertion_operations'],'csv_observer_events':event_count,'print_formats':len(formats),'synthesized_assertion_instances':assertion_count,'source_stage_archive':source['snapshot'],'resource_audit':resource})
assert seen==expected and len(rows)==expected_count and all(D(f)==h for f,h in pins.items())
result={'status':'passed','phase':args.phase,'verified_native_sdk_source_resource_and_activation_cells':len(rows),'compiler_sha256':launch['compiler']['sha256'],'activation':dict(activation),'cells':rows,'input_sha256':pins,'scope':'Exact full counter/assert/print option crossbar on F2/Vitis for source-admitted original unit recipes. Whole original hardware/duration/workload retained; imported ordinary PrintFOps observed and source assertions retained. Actual CSV/success events, counter printf formats, original printf formats and assertion messages checked per selected mode. Generated simulator/SDK/resources complete and original GroundTestclock/success preserved. Snapshot resolution preserves the actual executed pre-observer source epoch. Other target/options/platform combinations and host adaptations remain unfinished.','full_matrix_complete':False}
matrix.write_json(out/('verification-'+args.phase+'.json'),result);print('Actual source-preserving unit feature crossbar verified',len(rows),dict(activation),flush=True)
