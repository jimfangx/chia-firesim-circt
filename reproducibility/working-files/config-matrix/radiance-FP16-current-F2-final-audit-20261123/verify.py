from pathlib import Path
import hashlib,json,sys
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
pins={str(Path(__file__)):digest(Path(__file__))}
def absorb(path):
 d=load(path);pins[str(path)]=digest(path)
 for p,h in d.get('input_sha256',{}).items():
  assert digest(p)==h,p
  if p in pins:assert pins[p]==h
  pins[p]=h
 return d
source=base/'radiance-FP16-current-F2-20261123';products=base/'radiance-FP16-current-F2-products-v3-20261123'
fidelity=absorb(source/'original-fidelity-v3-verification.json')
assert fidelity['status']=='passed_complete_original_FP16_compute_memory_and_annotations_with_explicit_trace_enumeration_change'
assert fidelity['module_definitions']==13233 and fidelity['annotation_objects']==24716
assert not any(fidelity['module_differences'].values())
assert len(fidelity['private_helper_renames'])==8
assert fidelity['private_DPU_annotation_renames']=={'firrtl.transforms.DontTouchAnnotation':104,'firrtl.transforms.DedupGroupAnnotation':8}
trace=fidelity['trace_observer_enumeration'];assert trace['original_lane_to_current_lane']=={str(k):v for k,v in enumerate([5,7,0,8,4,3,2,6,1])}
assert trace['all_nine_payload_clock_reset_routes_verified'] and not trace['numeric_trace_stream_order_preserved']
assert trace['changed_payload_routes']==trace['changed_clock_routes']==trace['changed_reset_routes']==8
assert len(trace['negative_controls'])==3 and all(c['rejected'] for c in trace['negative_controls'])
rows=list(source.glob('rows/*/result.json'));assert len(rows)==1;path=rows[0];row=load(path)
assert row['target']=='chipyard.RadianceFP16ClusterConfig' and row['platform']=='f2' and row['status']=='compiled'
assert row['returncode']==0 and not row['timeout']
assert row['compiler_sha256']=='e99cc14134d7e0c890e545ac71e538a1eb37dda4d3da45a7365a8c0768fa76f6'
assert row['frontend_sha256']=='99140b6f8082be67a3b056d85906d15b847de0c824b58c6cc32a79dae308c2ea'
assert digest(row['command'][0])==row['compiler_sha256'];pins[row['command'][0]]=row['compiler_sha256'];pins[str(path)]=digest(path)
candidate=path.parent/'candidate';actual,error=matrix.complete_files(candidate,'f2');assert not error and actual==row['products'] and len(actual)==161
for directory,hashes in [(candidate,row['products']),(Path(row['input_dir']),row['inputs'])]:
 for name,h in hashes.items():
  p=directory/name;assert digest(p)==h;pins[str(p)]=h
consumer=absorb(products/'verification.json');assert consumer['status']=='passed_original_FP16_Radiance_F2_native_SDK_resources_and_full_RTL_consumer' and consumer['selected_rows']==1
case,=consumer['cases'];assert case['row_id']==row['row_id'] and case['platform']=='f2' and case['status']=='passed' and case['returncode']==0 and not case['error_lines']
assert case['native_receipt_sha256']==digest(path)
sdkpath=products/'sdk'/row['row_id']/'result.json';sdk=absorb(sdkpath)
assert sdk['returncode']==0 and sdk['compiler_receipt_sha256']==digest(path) and sdk['original_bridge_constructors_retained'] and sdk['memory_origins_bound_to_rtl']
assert case['SDK_receipt_sha256']==digest(sdkpath)
resourcepath=products/row['row_id']/'resource-verification.json';resources=absorb(resourcepath)
assert resources['status']=='passed' and not resources['errors'] and len(resources['required_files'])==167 and len(resources['header_only_resources'])==18
assert len(case['original_FPnew_regions'])==13 and len({x['resource'] for x in case['original_FPnew_regions']})==13
command=case['command'];assert '--lint-only' in command and '--timing' in command and '-DSYNTHESIS' in command and command[command.index('--top-module')+1]=='FPGATop'
assert not any(x.startswith('-Wno-') and x!='-Wno-fatal' for x in command)
config=products/row['row_id']/'original-fpnew-rules.vlt';lines=config.read_text().splitlines();assert lines[0]=='`verilator_config' and len(lines)==14
for line,region in zip(lines[1:],case['original_FPnew_regions']):
 assert line=='lint_off -rule BLKANDNBLK -file '+json.dumps(str(products/row['row_id']/'payload/FireSim-generated.sv'))+' -lines '+str(region['first_line'])+'-'+str(region['last_line'])
log=products/row['row_id']/'full-synthesis-lint.log';assert digest(log)==case['log_sha256'];pins[str(log)]=digest(log)
assert all(digest(p)==h for p,h in pins.items())
record=dict(status='passed_independent_original_e99_FP16_Radiance_F2_native_fidelity_SDK_resources_and_full_RTL_audit',input_sha256=pins,verified_artifacts=len(pins),target=row['target'],platform='f2',compiler_sha256=row['compiler_sha256'],frontend_sha256=row['frontend_sha256'],original_hardware_definitions=13233,original_annotation_objects=24716,original_cores=8,published_products=161,resource_files=167,header_resources=18,trace_observer_enumeration=trace,native_seconds=row['seconds'],native_receipt=str(path),SDK_receipt=str(sdkpath),resource_receipt=str(resourcepath),consumer_receipt=str(products/'verification.json'),scope='Original eight-core FP16 Radiance with16x16Gemmini32KiBaccumulator128KiBsharedmemory, complete current source frontend and frozene99. Whole original compute/memory/annotation preservation with exact privateDPU alpha-renames, two previously proved resource repairs and explicit24coupledtrace observer enumeration changes; numeric trace stream ordering differs. Actual native/SDK/resources/full stagedFPGATop synthesisRTL pass with original13FPnew scoped diagnostic regions. No latest3c7 replay, other platform/option/runtime/FPGA or fullmatrix pass.',full_matrix_complete=False)
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(pins),'independently verified artifacts',flush=True)
