from pathlib import Path
import argparse,json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from hardware_fidelity import compare
from verify_blackboxes import audit
D=matrix.digest
parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['first-source-workload','first-f2-vitis','all-platforms'],required=True);args=parser.parse_args()
launch=json.loads((out/'launch.json').read_text());phase=next(p for p in launch['phases'] if p['name']==args.phase);assert phase['native_returncode']==phase['sdk_returncode']==0
summaryfile=out/('summary-'+args.phase+'.json');sdkfile=out/('sdk-'+args.phase+'.json');summary=json.loads(summaryfile.read_text());sdk=json.loads(sdkfile.read_text());assert summary['selection_complete'] and summary['counts']=={'compiled':summary['planned_rows']} and sdk['verified_rows']==summary['planned_rows'] and sdk['status']=='passed'
inventory=root/'.local/config-matrix/additional-unit-inventory-workload-20261122/inventory.json';manifest=json.loads(inventory.read_text());targets={t['name']:t for t in manifest['targets']}
expected={(t,p) for t in summary['targets'] for p in summary['platforms']};count={'first-source-workload':1,'first-f2-vitis':6,'all-platforms':30}[args.phase];assert len(expected)==count
pins={str(p):D(p) for p in [Path(__file__),summaryfile,sdkfile,inventory,out/'source-verification-functional.json',root/'automation/config_matrix/verify_blackboxes.py',root/'automation/config_matrix/hardware_fidelity.py',root/'automation/config_matrix/unit_library_run.py',root/'automation/config_matrix/freeze_testchip_tables.py']}
seen=set();verified=[]
for p in out.glob('rows/*/result.json'):
 r=json.loads(p.read_text());k=r['target'],r['platform']
 if k not in expected:continue
 assert k not in seen and not any(v for a,v in r['settings'].items() if a!='nic_mode');seen.add(k)
 assert r['status']=='compiled' and r['returncode']==0 and r['compiler_sha256']==launch['compiler']['sha256'] and r['frontend_sha256']==manifest['frontend_sha256']
 src=Path(r['input_dir']);assert all(D(src/n)==h for n,h in r['inputs'].items())
 candidate=p.parent/'candidate';assert all(D(candidate/n)==h for n,h in r['products'].items())
 runtime=out/'sdk'/r['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p) and all(D(p)==h for p,h in check['input_sha256'].items())
 resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 target=targets[r['target']];short=target['name'].rsplit('.',1)[-1]
 original=Path(target['original_workload_fir']) if 'original_workload_fir' in target else root/'.local/config-matrix/additional-unit-fidelity-20261122'/(short+'-original')/'FireSim.fir'
 fidelity=compare(original,src/'FireSim.fir','TestHarness');assert fidelity['status']=='passed';originalcount=fidelity['identical_reachable_definitions']
 freeze=None
 if 'original_workload_fir' in target:
  inputrecord=src/'result.json';source=json.loads(inputrecord.read_text());ref=source['original_workload_freeze'];frozenfile=Path(ref['path']);assert D(frozenfile)==ref['sha256'];freeze=json.loads(frozenfile.read_text())
  assert freeze['status']=='passed' and freeze['original_workload_table_entries_preserved']==256 and freeze['identical_original_harness_definitions']==3733==originalcount
  assert all(D(p)==h for p,h in freeze['input_sha256'].items()) and D(src/'FireSim.fir')==freeze['output_sha256'] and D(original)==target['original_workload_fir_sha256']
  pins.update({str(f):D(f) for f in [inputrecord,frozenfile]})
 else:assert originalcount==525
 clockfile=candidate/'post-bridge-clocks-all.json';ground=[a for a in json.loads(clockfile.read_text()) if 'GroundTestBridgeModule' in a.get('widgetClass','')];assert len(ground)==1 and ground[0]['clockInfo']=={'divisor':1,'multiplier':1,'name':'base'} and ground[0]['channelMapping']=={'success':'bridge_success'}
 pins.update({str(f):D(f) for f in [p,runtime,clockfile,src/'FireSim.fir',original]})
 verified.append({'target':r['target'],'platform':r['platform'],'row_id':r['row_id'],'identical_original_harness_definitions':originalcount,'canonical_fresh_original_workload_preservation':freeze is not None,'original_workload_table_entries':256 if freeze else None,'resource_audit':resource})
assert seen==expected and len(verified)==count and all(D(p)==h for p,h in pins.items())
result={'status':'passed','phase':args.phase,'verified_native_sdk_source_and_resource_cells':count,'compiler_sha256':launch['compiler']['sha256'],'frontend_sha256':manifest['frontend_sha256'],'cells':verified,'input_sha256':pins,'scope':'Source-original Tensor/TestChip unit recipes with all original hardware, clocks, tests, durations and original randomized workload literals retained. Actual canonical fresh Java+workload-preservation path exercised for TestChip, complete original3733definitions unchanged; Tensor525definitions unchanged. Complete native products, SDK and RTL-resource closure, originalGroundTest success/clock. Other platforms, options, host interfaces and VLSI purpose assessments remain separate incomplete work. No runtime/full matrix completion claim.','full_matrix_complete':False}
matrix.write_json(out/('verification-'+args.phase+'.json'),result);print('Additional original UnitTest native+SDK+source+resource cells verified',count,args.phase,flush=True)
