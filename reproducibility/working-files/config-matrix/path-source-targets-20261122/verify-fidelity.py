from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from hardware_fidelity import compare
import matrix
references=json.loads((out/'reference-results.json').read_text());assert references['all_invocations_finished'] and all(r['returncode']==0 for r in references['elaborations'])
results=[];pending=[];directory=out/'fidelity';directory.mkdir(exist_ok=True)
for reference in references['elaborations']:
 target=reference['target'];matches=[p for p in out.glob('inputs/*/result.json') if json.loads(p.read_text()).get('target')==target and json.loads(p.read_text()).get('status')=='elaborated']
 if not matches:pending.append(target);continue
 assert len(matches)==1
 source=Path(reference['output']);assert all(matrix.digest(source/n)==h for n,h in reference['products'].items())
 result_path=directory/(target.rsplit('.',1)[-1]+'.json')
 result=compare(source/'FireSim.fir',matches[0].parent/'FireSim.fir','ChipTop')
 assert result['status']=='passed',(target,result['changed_definitions'])
 matrix.write_json(result_path,result);results.append({'target':target,'identical_complete_chiptop_definitions':result['identical_reachable_definitions'],'path':str(result_path),'sha256':matrix.digest(result_path)})
 print(target,result['identical_reachable_definitions'],'ChipTop definitions identical',flush=True)
matrix.write_json(directory/'verification.json',{'status':'passed' if not pending else 'partial','target_comparisons':results,'pending_targets':pending,'source_reference_receipt_sha256':matrix.digest(out/'reference-results.json'),'scope':'Complete original TestHarness versus FireSim ChipTop module definitions and instance graph, ignoring source locations only. Every external source file remains separately verified by resource closure audits. Pending targets not credited.','full_matrix_complete':False})
