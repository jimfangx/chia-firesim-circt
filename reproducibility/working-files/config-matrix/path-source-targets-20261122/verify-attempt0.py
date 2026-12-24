from pathlib import Path
import json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
D=matrix.digest
terminal=json.loads((out/'terminal.json').read_text());summary=json.loads((out/'summary.json').read_text());sdk=json.loads((out/'sdk/verification.json').read_text())
assert terminal['all_invocations_finished'] and terminal['native_returncode']==terminal['sdk_returncode']==0
assert summary['counts']=={'compiled':40} and summary['selection_complete'] and sdk['verified_rows']==40 and sdk['selection_complete']
source=json.loads((out/'fidelity/verification.json').read_text());assert source['status']=='passed' and len(source['target_comparisons'])==4
expected={(t,p) for t in summary['targets'] for p in summary['platforms']};assert len(expected)==40
pins={str(p):D(p) for p in [Path(__file__),out/'terminal.json',out/'summary.json',out/'sdk/verification.json',out/'fidelity/verification.json',root/'automation/config_matrix/verify_blackboxes.py']};results=[]
for p in out.glob('rows/*/result.json'):
 row=json.loads(p.read_text());assert row['status']=='compiled'
 runtime=out/'sdk'/row['row_id']/'result.json';check=json.loads(runtime.read_text());assert check['returncode']==0 and check['compiler_receipt_sha256']==D(p)
 assert all(D(f)==h for f,h in check['input_sha256'].items())
 directory=Path(row['input_dir']);resource=audit(directory/'FireSim.fir',directory/'FireSim.anno.json',p.parent/'candidate');assert resource['status']=='passed',resource['errors']
 path_files=[f for f,r in resource['required_files'].items() if 'firrtl.transforms.BlackBoxPathAnno' in r['source_kinds']];assert len(path_files)>0
 pins.update({str(f):D(f) for f in [p,runtime]})
 results.append({'target':row['target'],'platform':row['platform'],'row_id':row['row_id'],'path_sources_exported':path_files,'resource_audit':resource})
assert len(results)==40 and {(r['target'],r['platform']) for r in results}==expected
assert all(D(p)==h for p,h in pins.items())
record={'status':'passed','verified_unique_native_sdk_and_resource_cells':40,'targets':summary['targets'],'platforms':summary['platforms'],'compiler_sha256':summary['compiler_sha256'],'frontend_sha256':sdk['frontend_epochs'][0],'source_target_fidelity':source['target_comparisons'],'cells':results,'input_sha256':pins,'scope':'Four exact original AES/CVA6/Ibex/LargeNVDLA targets on all ten platforms. Fresh source-preserving frontend epoch, full original ChipTop definition fidelity, native complete collateral, actual SDK and required external RTL source closure. Earlier40source-incomplete rows remain historical evidence; no re-labeling of their compiler/frontend epochs. Native success does not establish FPGA resource fit, physical timing or runtime execution. Other profiles and full matrix remain incomplete.','full_matrix_complete':False}
matrix.write_json(out/'verification.json',record);print('40new source-preserving native+SDK+RTL resource cells verified on all10platforms',flush=True)
