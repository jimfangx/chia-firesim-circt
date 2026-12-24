from pathlib import Path
import sys,json,hashlib,re
root=Path('/scratch/jfx/fsim-circt');sys.path.insert(0,str(root/'automation/config_matrix'));from verify_blackboxes import audit
out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
f=next(out.glob('rows/*/result.json'));r=load(f);source=Path(r['input_dir']);candidate=f.parent/'candidate';sdk=out/'sdk'/r['row_id']/'result.json';assert load(sdk)['returncode']==0 and load(sdk)['compiler_receipt_sha256']==D(f)
core=out/'source-fidelity/verification.json';assert load(core)['status']=='passed';nested=[i for m in load(core)['reference_renamed_definitions'] for i in m['nested_adapter_instances']];assert nested==['debug_rob_push_wb'],nested
closure=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert closure['status']=='passed';assert not any(n.startswith('DebugROB') for n in closure['active_source_external_modules'])
sv=(candidate/'FireSim-generated.sv').read_text();fpu=re.search(r'^module FPU\b.*?(?=^endmodule)',sv,re.S|re.M)[0];match=re.search(r'\bSourceDebugROBPushWb\s+m\s*\((.*?)\);',fpu,re.S);assert match
bindings={n:v.strip() for n,v in re.findall(r'\.(\w+)\s*\(([^()]*)\)',match[1])};assert bindings['io_valid']=='load_wb' and bindings['io_clock']=='clock' and bindings['io_reset']=='reset',bindings
meta_file=next(source.glob('*.debugrob.json'));meta=load(meta_file);assert len(meta['endpoints'])==5
pp=next(a['widgetConstructorKey'] for a in load(source/'FireSim.anno.json') if a.get('widgetClass')=='midas.widgets.PeekPokeBridgeModule');widths={p['name']:p['fieldWidth'] for p in pp['peeks']+pp['pokes']}
for e in meta['endpoints']:
 assert widths[e['request']]==e['request_width']
 if e['response']:assert widths[e['response']]==e['response_width']==774
record={'status':'passed_native_sdk_resources_nonadapter_fidelity','target':r['target'],'compiler_sha256':r['compiler_sha256'],'input_sha256':{str(p):D(p) for p in [f,sdk,core,meta_file,candidate/'FireSim-generated.sv',Path(__file__)]},'source_fidelity':load(core),'resource_audit':closure,'conditional_FPU_helper_final_RTL_bindings':bindings,'conditional_valid_preserved':True,'endpoint_count':5,'scope':'Rocket F2 cell: native/SDK/resource closure and all DigitalTop nonadapter source bodies preserved including nested FPU helper. Final RTL conditional helper valid remains load_wb. Full original FPU differential timing and source-shim/host runtime transport validation remain pending.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Rocket native/SDK/source fidelity audited',flush=True)
