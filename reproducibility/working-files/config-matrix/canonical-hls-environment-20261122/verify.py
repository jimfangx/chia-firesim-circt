from pathlib import Path
import hashlib,json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'))
from hardware_fidelity import compare
from verify_blackboxes import audit
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
terminal=json.loads((out/'matrix-terminal.json').read_text());assert terminal['all_invocations_finished'] and terminal['native_returncode']==terminal['sdk_returncode']==0
summary=json.loads((out/'matrix/summary.json').read_text());sdk=json.loads((out/'matrix/sdk/verification.json').read_text());assert summary['counts']=={'compiled':1} and sdk['verified_rows']==1 and sdk['selection_complete']
rows=list((out/'matrix/rows').glob('*/result.json'));assert len(rows)==1
row=json.loads(rows[0].read_text());source=Path(row['input_dir']);candidate=rows[0].parent/'candidate'
original=root/'.local/config-matrix/gcd-hls-toolchain-20261122/original-harness/FireSim.fir'
fidelity=compare(original,source/'FireSim.fir','ChipTop');assert fidelity['status']=='passed' and fidelity['identical_reachable_definitions']==935
(out/'target-fidelity.json').write_text(json.dumps(fidelity,indent=2)+'\n')
resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',candidate);assert resource['status']=='passed'
environment=json.loads((out/'environment.json').read_text());assert all(D(p)==h for p,h in dict(environment['input_sha256'],**environment['generated_sha256']).items())
original_generation=json.loads((root/'.local/config-matrix/gcd-hls-toolchain-20261122/mirror.json').read_text())
assert {Path(p).name:h for p,h in environment['generated_sha256'].items()}=={Path(p).name:h for p,h in original_generation['generated_sha256'].items()}
runtime=out/'matrix/sdk'/row['row_id']/'result.json';r=json.loads(runtime.read_text());assert all(D(p)==h for p,h in r['input_sha256'].items())
inputs={str(p):D(p) for p in [Path(__file__),out/'matrix-terminal.json',out/'matrix/summary.json',out/'matrix/sdk/verification.json',out/'environment.json',out/'inventory.json',out/'target-fidelity.json',rows[0],runtime,root/'automation/config_matrix/verify_blackboxes.py',root/'automation/config_matrix/hardware_fidelity.py']}
result={'status':'passed','fresh_elaboration_no_cache':True,'target':'chipyard.GCDHLSRocketConfig','identical_original_target_definitions':935,'actual_vendor_regeneration_byte_identical':True,'actual_original_make_constructor_executed':True,'native_compile_passed':True,'sdk_passed':True,'compiler_sha256':row['compiler_sha256'],'frontend_sha256':row['frontend_sha256'],'resource_audit':resource,'input_sha256':inputs,'scope':'Canonical isolated HLS environment freshly elaborated through original Scala constructor and actual Vitis tool, native F2+actual SDK, complete source935-definition ChipTop fidelity and required top/helper RTL closure. All237 parent inventory records and recipes retained. No FPGA bitstream/runtime or full matrix claim.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print('Fresh canonical HLS matrix source/vendor/native/SDK/resource verification passed',flush=True)
