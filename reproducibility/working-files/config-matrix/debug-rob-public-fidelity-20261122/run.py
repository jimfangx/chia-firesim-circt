from pathlib import Path
import json,hashlib,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));from debug_rob_fidelity import verify
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());originals={load(p)['target']:p.parent/'FireSim.fir' for p in (root/'.local/config-matrix/current-frontend-debugrob-eligibility-20261120/inputs').glob('*/result.json')};matrix=root/'.local/config-matrix/debug-rob-public-matrix-20261122';rows=[];pins={str(p):D(p) for p in [Path(__file__),root/'automation/config_matrix/debug_rob_fidelity.py']}
# Audit the selected five F2 public frontend cells independently of the live
# ten-platform sweep; do not mutate its rows, source or selection manifests.
for f in sorted(matrix.glob('rows/*/result.json')):
 r=load(f)
 if r['platform']!='f2' or r['status']!='compiled':continue
 dest=out/r['target'];report=verify(originals[r['target']],Path(r['input_dir'])/'FireSim.fir',dest);rows.append({'target':r['target'],'native_receipt_sha256':D(f),'fidelity_sha256':D(dest/'verification.json'),'identical_nonadapter_definitions':report['identical_nonadapter_definitions'],'adapter_reference_definitions':report['reference_renamed_definitions']});print('Public source fidelity audited',r['target'],flush=True)
assert len(rows)==5
assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps({'status':'passed','verified_cells':5,'input_sha256':pins,'rows':rows,'scope':'All five public source-backed DebugROB F2 cells: complete DigitalTop nonadapter hardware fidelity to original target definitions, including conditional FPU helper. Adapter timing and runtime transport require separate proofs.','full_matrix_complete':False},indent=2)+'\n')
