from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest
terminal=json.loads((out/'launch-all.json').read_text());summary=json.loads((out/'summary-all-platforms.json').read_text());sdk=json.loads((out/'sdk-all-platforms.json').read_text())
phase=next(p for p in terminal['phases'] if p['name']=='all-platforms'); assert phase['native_returncode']==phase['sdk_returncode']==0
assert summary['counts']=={'compiled':120} and summary['selection_complete'] and sdk['verified_rows']==120 and sdk['selection_complete']
expected={(t,p) for t in summary['targets'] for p in summary['platforms']};rows=[];pins={str(p):D(p) for p in [Path(__file__),out/'summary-all-platforms.json',out/'sdk-all-platforms.json',out/'source-verification.json',root/'automation/config_matrix/verify_blackboxes.py']}
for p in out.glob('rows/*/result.json'):
 r=json.loads(p.read_text())
 if (r['target'],r['platform']) not in expected or any(v for k,v in r['settings'].items() if k!='nic_mode'):continue
 assert r['status']=='compiled'
 runtime=out/'sdk'/r['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p)
 assert all(D(f)==h for f,h in check['input_sha256'].items())
 candidate=p.parent/'candidate';source=Path(r['input_dir']);resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 annotations=json.loads((candidate/'post-bridge-clocks-all.json').read_text());ground=[a for a in annotations if 'GroundTestBridgeModule' in a.get('widgetClass','')]
 assert len(ground)==1 and ground[0]['clockInfo']=={'divisor':1,'multiplier':1,'name':'base'} and ground[0]['channelMapping']=={'success':'bridge_success'}
 fid=out/'fidelity'/(r['target'].rsplit('.',1)[-1]+'.json');fidelity=json.loads(fid.read_text());assert fidelity['status']=='passed'
 pins.update({str(f):D(f) for f in [p,runtime,fid,candidate/'post-bridge-clocks-all.json']})
 rows.append({'target':r['target'],'platform':r['platform'],'row_id':r['row_id'],'identical_original_harness_definitions':fidelity['identical_reachable_definitions'],'source_groundtest_clock_and_success_binding':ground[0],'resource_audit':resource})
assert len(rows)==len(expected)==120
assert all(D(p)==h for p,h in pins.items())
result={'status':'passed','verified_native_sdk_and_resource_cells':120,'targets':summary['targets'],'platforms':summary['platforms'],'compiler_sha256':summary['compiler_sha256'],'frontend_sha256':sdk['frontend_epochs'][0],'cells':rows,'input_sha256':pins,'scope':'All12 source-complete original standalone unit-test targets across ten platforms,120native+SDK+resource checks and complete original TestHarness source fidelity. GroundTestBridge receives original success on its1:1clock. Current source61classes match parent frontend bytes. Remaining targets/selectors and platform/feature axes are separate work; no runtime or full matrix completion claim.','full_matrix_complete':False}
matrix.write_json(out/'verification-baseline120.json',result);print('All120original unit-test baseline platform native+SDK+source/resource cells verified',flush=True)
