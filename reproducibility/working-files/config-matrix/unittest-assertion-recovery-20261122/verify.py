from pathlib import Path
import argparse,json,re,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest
parser=argparse.ArgumentParser();parser.add_argument('--first',action='store_true');args=parser.parse_args()
launch=json.loads((out/'launch.json').read_text());assert launch['stack_limit_bytes']==8*1024*1024
phase=next(p for p in launch['phases'] if p['name']==('first-amba' if args.first else 'all-original-crashes'))
assert phase['native_returncode']==phase['sdk_returncode']==0
if not args.first:assert launch['all_invocations_finished']
assert all(D(p)==h for p,h in launch['input_sha256'].items())
def key(r):return (r['target'],r['platform'],tuple(sorted(r['settings'].items())))
original={}
for p in launch['original_failure_receipts']:
 r=json.loads(Path(p).read_text());assert r['returncode']==-11;original[key(r)]=(p,r)
if args.first:original={k:v for k,v in original.items() if k[0].endswith('.AMBAUnitTestConfig') and k[1]=='f2' and not dict(k[2])['prints']}
expected_count=1 if args.first else 12;assert len(original)==expected_count
pins={str(p):D(p) for p in [Path(__file__),root/'automation/config_matrix/verify_blackboxes.py',Path(launch['compiler']['path']),root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json']}
records=[];seen=set();comparison=None
for p in out.glob('rows/*/result.json'):
 r=json.loads(p.read_text());k=key(r)
 if k not in original:continue
 assert k not in seen and r['status']=='compiled' and r['returncode']==0;seen.add(k)
 oldfile,old=original[k]
 assert r['compiler_sha256']==launch['compiler']['sha256'] and r['compiler_sha256']!=old['compiler_sha256']
 assert r['frontend_sha256']==old['frontend_sha256'] and r['inputs']==old['inputs']
 src=Path(r['input_dir']);assert all(D(src/f)==h for f,h in r['inputs'].items())
 candidate=p.parent/'candidate';assert all(D(candidate/f)==h for f,h in r['products'].items())
 sdkfile=out/'sdk'/r['row_id']/'result.json';sdk=json.loads(sdkfile.read_text());assert sdk['returncode']==0 and sdk['compiler_receipt_sha256']==D(p) and all(D(f)==h for f,h in sdk['input_sha256'].items())
 resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',candidate);assert resource['status']=='passed',resource['errors']
 debugfile=candidate/'post-debug-synthesis-all.json';debug=json.loads(debugfile.read_text());asserts=[a for a in debug if a.get('widgetClass')=='midas.widgets.AssertBridgeModule'];count=sum(len(a['widgetConstructorKey']['assertMessages']) for a in asserts);assert count>0
 failed_debug=Path(oldfile).parent/'candidate/post-debug-synthesis-all.json';assert debugfile.read_bytes()==failed_debug.read_bytes(),'assertions/metadata changed from original failure'
 logfile=p.parent/'stdout.log';log=logfile.read_text();m=re.search(r'Synthesized (\d+) target assertion instances',log);assert m and int(m[1])==count
 groundfile=candidate/'post-bridge-clocks-all.json';ground=[a for a in json.loads(groundfile.read_text()) if 'GroundTestBridgeModule' in a.get('widgetClass','')];assert len(ground)==1 and ground[0]['clockInfo']=={'divisor':1,'multiplier':1,'name':'base'} and ground[0]['channelMapping']=={'success':'bridge_success'}
 if r['target'].endswith('.AMBAUnitTestConfig') and r['platform']=='f2' and not r['settings']['prints']:
  probe=root/'.local/config-matrix/large-assert-stack-probe-20261122';proof=json.loads((probe/'verification.json').read_text());assert proof['returncode']==0 and proof['diagnostic_stack_soft_bytes']==128*1024*1024
  same={}
  manifest_relocation=None
  for f,h in r['products'].items():
   if f=='firrtl_black_box_resource_files.f':
    before=(probe/'candidate'/f).read_text();oldprefix=str(probe/'candidate')+'/'
    lines=before.splitlines(keepends=True);assert lines and all(line.startswith(oldprefix) for line in lines)
    relocated=''.join(str(candidate)+'/'+line[len(oldprefix):] for line in lines)
    assert (candidate/f).read_text()==relocated
    for line in lines:
     name=line[len(oldprefix):].rstrip('\n');assert D(probe/'candidate'/name)==D(candidate/name)
    manifest_relocation={'file':f,'old_sha256':D(probe/'candidate'/f),'new_sha256':h,'only_change':'Exact output-directory prefix relocation, retaining ordered basenames, payload hashes and line endings.'}
   else:
    assert D(probe/'candidate'/f)==h,f
    same[f]=h
  for f in ['fame-output-selection.json','fame-input-selection.json','post-debug-synthesis-all.json']:
   assert (candidate/f).read_bytes()==(probe/'candidate'/f).read_bytes();same[f]=D(candidate/f)
  assert count==12340
  comparison={'original_compiler_stack_bytes':128*1024*1024,'fixed_compiler_stack_bytes':8*1024*1024,'byte_identical_complete_products_and_ordered_analysis':same,'retained_assertion_instances':count,'resource_manifest_relocation':manifest_relocation,'scope':'Full mainSV, SDK headers, exported resource payloads and platform collateral identical to the original compiler successful stack-only diagnostic, plus identical FAME input/output selection and all original assertion messages. Resource manifest differs only by exact output-directory relocation.'}
  pins[str(probe/'verification.json')]=D(probe/'verification.json')
 for f in [p,Path(oldfile),sdkfile,debugfile,failed_debug,groundfile,logfile]:pins[str(f)]=D(f)
 records.append({'target':r['target'],'platform':r['platform'],'settings':r['settings'],'row_id':r['row_id'],'original_failure_row_id':old['row_id'],'original_returncode':-11,'fixed_returncode':0,'unchanged_original_assertion_instances':count,'resource_audit':resource})
assert seen==set(original) and len(records)==expected_count and comparison
assert all(D(p)==h for p,h in pins.items())
result={'status':'passed','verified_recovered_native_sdk_resource_cells':len(records),'compiler_sha256':launch['compiler']['sha256'],'stack_limit_bytes':8*1024*1024,'same_hardware_comparison':comparison,'cells':records,'input_sha256':pins,'scope':'Exact original native SIGSEGV cases recovered with source-preserving explicit dependency worklists, normal8MiB stack, complete original assertion metadata and actualSDK/resource checks. Historical failure receipts remain unchanged. Broader option/target/platform matrix remains incomplete.','full_matrix_complete':False}
name='verification-first.json' if args.first else 'verification-all12.json';matrix.write_json(out/name,result);print('Assertion recovery verified',len(records),'native+SDK+resources; AMBA12340asserts and full products byte-identical',flush=True)
