from pathlib import Path
from collections import Counter
import hashlib,itertools,json
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
full=load(out/'verification-all168.json');launch=load(out/'launch.json');sdk=load(out/'sdk-all168.json');summary=load(out/'summary-all168.json')
assert full['status']=='passed' and full['verified_cells']==168 and launch['all_invocations_finished']
assert sdk['status']=='passed' and sdk['verified_rows']==168 and sdk['selection_complete']
assert summary['counts']=={'compiled':168} and summary['selection_complete']
memories=next(p for p in launch['phases'] if p['name']=='all168')['memories'];assert len(set(memories))==14
expected=set(itertools.product(['f2','vitis'],memories,['','WithAutoCounter','WithAutoCounterPrintf'],['','WithSynthAsserts']));seen=set();activation=Counter();receipts={}
for item in full['rows']:
 settings=item['settings'];key=(item['platform'],settings['memory'],settings['counter'],settings['asserts']);assert key in expected and key not in seen;seen.add(key)
 p=out/'rows'/item['row_id']/'result.json';r=load(p);assert D(p)==item['receipt_sha256'] and r['status']=='compiled' and r['returncode']==0
 assert r['target']=='chipyard.GCDHLSRocketConfig' and r['settings']==settings and r['platform']==item['platform']
 sp=out/'sdk'/item['row_id']/'result.json';sr=load(sp);assert D(sp)==item['sdk_receipt_sha256'] and sr['returncode']==0 and sr['compiler_receipt_sha256']==D(p)
 assert item['csv_events']==int(settings['counter']=='WithAutoCounter') and item['counter_printf_formats']==int(settings['counter']=='WithAutoCounterPrintf')
 assert bool(item['assertion_messages'])==bool(settings['asserts'])
 if item['csv_events']:activation['nonempty_csv_cells']+=1
 if item['counter_printf_formats']:activation['nonempty_counter_printf_cells']+=1
 if item['assertion_messages']:activation['nonempty_assertion_cells']+=1
 resource=item['resource_audit'];assert resource['status']=='passed' and not resource['errors'] and 'HLSGCDAccelBlackBox' in resource['active_source_external_modules']
 for name in ['HLSGCDAccelBlackBox.v','HLSGCDAccelBlackBox_flow_control_loop_pipe.v']:
  contract=resource['required_files'][name];paths=resource['emitted_files'][name];assert len(paths)==1
  assert D(paths[0])==resource['input_sha256'][paths[0]]
  assert D(paths[0]) in {contract['sha256'],contract['without_terminal_lf_sha256'],contract['with_compiler_banner_sha256'],contract['with_compiler_banner_without_terminal_lf_sha256']}
 if not settings['counter']:assert item['observer_disabled_hardware_identity']
 receipts[str(p)]=D(p);receipts[str(sp)]=D(sp)
assert seen==expected and dict(activation)==full['activation']=={'nonempty_assertion_cells':84,'nonempty_csv_cells':56,'nonempty_counter_printf_cells':56}
record={'status':'passed','verified_cells':168,'expected_product':'14memory profiles x 3counter modes x 2assertion modes x F2/Vitis','activation':dict(activation),'receipts':receipts,'input_sha256':{str(p):D(p) for p in [Path(__file__),out/'verification-all168.json',out/'launch.json',out/'sdk-all168.json',out/'summary-all168.json']},'scope':'Independent completed-selection/receipt/activation and actual emitted original HLS top+helper audit. Full launcher proof separately records all native product, resource closure, source provenance, SDK and observer-disabled identity checks. No whole software or FPGA execution.','full_matrix_complete':False}
(out/'independent-all168-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('All168 original HLS busy selections independently audited',dict(activation))
