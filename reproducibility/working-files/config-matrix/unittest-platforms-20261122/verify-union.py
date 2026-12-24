from pathlib import Path
import collections,itertools,json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest
source=json.loads((out/'source-verification.json').read_text());assert source['status']=='passed'
assert all(D(p)==h for p,h in source['input_sha256'].items())
launch=json.loads((out/'launch-all.json').read_text());assert launch['all_invocations_finished'] and len(launch['phases'])==2
baseline=json.loads((out/'summary-all-platforms.json').read_text());features=json.loads((out/'summary-asserts-prints.json').read_text());sdk=json.loads((out/'sdk-asserts-prints.json').read_text())
assert baseline['counts']=={'compiled':120} and features['counts']=={'compiled':84,'compile_failed':12}
assert sdk['status']=='passed' and sdk['verified_rows']==180
axes=baseline['axes'];defaults={k:v[0] for k,v in axes.items()}
def key(target,platform,settings):return (target,platform,tuple(sorted(settings.items())))
expected={key(t,p,defaults) for t in source['complete_original_compositions'] for p in baseline['platforms']}
for t,p,a,b in itertools.product(source['complete_original_compositions'],['f2','vitis'],['','WithSynthAsserts'],['','WithPrintfSynthesis']):expected.add(key(t,p,dict(defaults,asserts=a,prints=b)))
assert len(expected)==192
pins={str(p):D(p) for p in [Path(__file__),out/'source-verification.json',out/'launch-all.json',out/'summary-all-platforms.json',out/'summary-asserts-prints.json',out/'sdk-asserts-prints.json',root/'automation/config_matrix/verify_blackboxes.py']}
seen=set();passed=[];failed=[];activation=collections.Counter()
for p in sorted(out.glob('rows/*/result.json')):
 r=json.loads(p.read_text());k=key(r['target'],r['platform'],r['settings']);assert k in expected and k not in seen;seen.add(k)
 assert r['compiler_sha256']==baseline['compiler_sha256']
 src=Path(r['input_dir']);assert all(D(src/f)==h for f,h in r['inputs'].items())
 pins[str(p)]=D(p)
 candidate=p.parent/'candidate'
 if r['status']!='compiled':
  assert r['status']=='compile_failed' and r['returncode']==-11 and r['settings']['asserts']=='WithSynthAsserts'
  failed.append({'target':r['target'],'platform':r['platform'],'settings':r['settings'],'row_id':r['row_id'],'returncode':r['returncode'],'receipt':str(p),'scope':'Real native SIGSEGV retained as failed; no timeout or eligibility exclusion.'});continue
 assert all(D(candidate/f)==h for f,h in r['products'].items())
 runtime=out/'sdk'/r['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p) and all(D(f)==h for f,h in check['input_sha256'].items())
 resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 groundfile=candidate/'post-bridge-clocks-all.json';ann=json.loads(groundfile.read_text());ground=[a for a in ann if 'GroundTestBridgeModule' in a.get('widgetClass','')]
 assert len(ground)==1 and ground[0]['clockInfo']=={'divisor':1,'multiplier':1,'name':'base'} and ground[0]['channelMapping']=={'success':'bridge_success'}
 debugfile=candidate/'post-debug-synthesis-all.json';debug=json.loads(debugfile.read_text())
 asserts=[a for a in debug if a.get('widgetClass')=='midas.widgets.AssertBridgeModule'];prints=[a for a in debug if 'PrintBridge' in a.get('widgetClass','')]
 count=sum(len(a['widgetConstructorKey']['assertMessages']) for a in asserts)
 if r['settings']['asserts']:assert count>0;activation['nonempty_assertion_cells']+=1
 if r['settings']['prints']:activation['printf_selected_cells']+=1;activation['printf_nonempty_cells']+=bool(prints)
 fid=out/'fidelity'/(r['target'].rsplit('.',1)[-1]+'.json');fidelity=json.loads(fid.read_text());assert fidelity['status']=='passed'
 pins.update({str(f):D(f) for f in [runtime,fid,groundfile,debugfile]})
 passed.append({'target':r['target'],'platform':r['platform'],'settings':r['settings'],'row_id':r['row_id'],'assertion_instances':count,'print_bridge_count':len(prints),'identical_original_harness_definitions':fidelity['identical_reachable_definitions'],'resource_audit':resource})
assert seen==expected and len(passed)==180 and len(failed)==12
assert all(D(p)==h for p,h in pins.items())
result={'status':'complete_with_native_failures','attempted_unique_cells':192,'verified_native_sdk_and_resource_passes':180,'native_segfault_cells':12,'compiler_sha256':baseline['compiler_sha256'],'option_activation':dict(activation),'passed_cells':passed,'failed_cells':failed,'input_sha256':pins,'scope':'Exact union120baseline all-platform cells plus72additional F2/Vitis assertion/printf selections. Original source tests, durations and GroundTest clock/success binding retained. Flag selections with no source PrintBridge metadata are explicitly not evidence of nonempty print synthesis. All12 actual native crashes retained as failures; separate fixed-compiler epoch recovery is pending. No runtime or full matrix completion claim.','full_matrix_complete':False}
matrix.write_json(out/'verification-union.json',result);print('Original UnitTest union verified:180native+SDK+resource passes;12nativeSIGSEGV failures;192exact cells',dict(activation),flush=True)
