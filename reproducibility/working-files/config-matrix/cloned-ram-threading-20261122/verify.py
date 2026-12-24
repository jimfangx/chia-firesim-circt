from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
D=matrix.digest
record_path=out/'native-results.json';record=json.loads(record_path.read_text())
assert record['all_invocations_finished'] and record['planned_cells']==len(record['cases'])==2
compiler=record['compiler'];assert D(compiler['path'])==compiler['sha256']
inputs={str(record_path):D(record_path),str(Path(__file__)):D(__file__)}
cases=[]
for row in record['cases']:
 assert row['status']=='compiled' and row['returncode']==row['sdk_returncode']==0
 assert row['original_bridge_constructors_retained'] and row['memory_origins_bound_to_rtl']
 assert all(D(p)==h for p,h in dict(row['input_sha256'],**row['sdk_input_sha256']).items())
 candidate=out/('native-'+row['name'])
 assert all(D(candidate/p)==h for p,h in row['products'].items())
 graph=row['model_graph'];assert graph['threading_requested'] and graph['shared_threads']==64 and graph['threaded_groups']>0
 assert row['selected_native_sram_definitions']>0
 cases.append({'target':row['target'],'platform':row['platform'],'profile':row['profile'],'shared_threads':64,'threaded_groups':graph['threaded_groups'],'selected_native_sram_definitions':row['selected_native_sram_definitions'],'native_compile_passed':True,'sdk_passed':True})
proofs=[]
for name in ['cloned-tile-frontend-v2-20261120','cloned-rocket-frontend-20261120']:
 p=out.parent/name/'target-module-comparison.json';r=json.loads(p.read_text());assert r['status']=='passed' and all(D(f)==h for f,h in r['input_sha256'].items())
 proofs.append({'path':str(p),'sha256':D(p)})
assert all(D(p)==h for p,h in inputs.items())
result={'status':'passed','verified_native_sdk_cells':2,'compiler':compiler,'cases':cases,'original_target_fidelity':proofs,'input_sha256':inputs,'scope':'Exact original64-clone BOOM and Rocket F2 RAM+threading cells, actual SRAM selection and actual64-thread group mapping, all native product hashes and SDK dependencies. Source clone/prototype fidelity has separate proofs. Frozen a816 compiler epoch; Vitis control13 and other platform/option cells remain separate.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print('Both original64-clone F2 RAM+threading native+SDK products verified',flush=True)
