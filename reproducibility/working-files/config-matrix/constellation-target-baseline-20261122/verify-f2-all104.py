from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
D=matrix.digest
inventory=out.parent/'constellation-inventory-v2-20261122/inventory.json'
manifest=json.loads(inventory.read_text())
eval_path=out.parent/'constellation-eval-audit-20261122/audit.json';evaluation=json.loads(eval_path.read_text());excluded=set(evaluation['excluded_targets']);assert len(excluded)==9
expected={r['name'] for r in manifest['targets']}-excluded;assert len(expected)==104
pins={str(p):D(p) for p in [inventory,eval_path,Path(__file__)]};cells=[]
for directory,summary_path,sdk_path in [(out,out/'summary-f2.json',out/'sdk-f2.json'),(out.parent/'constellation-platform-baseline-20261122',out.parent/'constellation-platform-baseline-20261122/summary.json',out.parent/'constellation-platform-baseline-20261122/sdk/verification.json')]:
 summary=json.loads(summary_path.read_text());sdk=json.loads(sdk_path.read_text());assert summary['selection_complete'] and sdk['selection_complete']
 pins.update({str(p):D(p) for p in [summary_path,sdk_path]})
 for p in directory.glob('rows/*/result.json'):
  row=json.loads(p.read_text())
  if row['platform']!='f2':continue
  assert row['status']=='compiled'
  runtime=directory/'sdk'/row['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p)
  for f,h in check['input_sha256'].items():
   assert f not in pins or pins[f]==h, 'Conflicting pinned file'
   pins[f]=h
  pins[str(runtime)]=D(runtime)
  cells.append({'target':row['target'],'row_id':row['row_id'],'receipt':str(p),'compiler_sha256':row['compiler_sha256'],'frontend_sha256':row['frontend_sha256']})
assert len(cells)==104 and {r['target'] for r in cells}==expected
assert len({r['compiler_sha256'] for r in cells})==len({r['frontend_sha256'] for r in cells})==1
assert all(D(p)==h for p,h in pins.items())
record={'status':'passed','platform':'f2','verified_unique_target_compile_sdk_cells':104,'original_source_dpi_exclusions':sorted(excluded),'compiler_sha256':cells[0]['compiler_sha256'],'frontend_sha256':cells[0]['frontend_sha256'],'cells':cells,'input_sha256':pins,'scope':'All104 named original standalone Constellation targets admitted by the source eligibility audit, F2 baseline native compilation and actual SDK. Nine source-original DPI evaluation configurations remain precise exclusions and are not passes; seven parameterized fragments remain pending. Source config class freshness and three representative whole-target fidelity proofs are separate. Other nine platforms for101targets and option axes are still running/pending.','full_matrix_complete':False}
(out/'verification-f2-all104.json').write_text(json.dumps(record,indent=2)+'\n');print('All104 admitted named standalone NoC targets F2 native+SDK verified',flush=True)
