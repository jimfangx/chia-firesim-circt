from pathlib import Path
import hashlib,json,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from verify_blackboxes import audit
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
summary=json.loads((out/'summary-all-platforms.json').read_text());sdk=json.loads((out/'sdk-all-platforms.json').read_text())
assert summary['counts']=={'compiled':10} and summary['selection_complete']
assert sdk['verified_rows']==10 and sdk['selection_complete']
inputs={str(p):D(p) for p in [out/'summary-all-platforms.json',out/'sdk-all-platforms.json',Path(__file__),root/'automation/config_matrix/verify_blackboxes.py']}
resources=[]
for p in out.glob('rows/*/result.json'):
 row=json.loads(p.read_text())
 assert row['status']=='compiled'
 runtime=out/'sdk'/row['row_id']/'result.json';r=json.loads(runtime.read_text());assert r['returncode']==0
 assert all(D(f)==h for f,h in r['input_sha256'].items())
 inputs.update({str(f):D(f) for f in [p,runtime]})
 source=Path(row['input_dir']);result=audit(source/'FireSim.fir',source/'FireSim.anno.json',p.parent/'candidate')
 assert result['status']=='passed',result['errors']
 assert all(n in result['required_files'] for n in ['HLSGCDAccelBlackBox.v','HLSGCDAccelBlackBox_flow_control_loop_pipe.v'])
 resources.append({'platform':row['platform'],'audit':result})
proofs={}
for name,path in {'source_target_fidelity':'target-fidelity.json','original_cpp_rtl':'source-rtl/verification.json','native_fame_clock_state':'fame-stateful-probe-v2/verification.json'}.items():
 p=root/'.local/config-matrix/gcd-hls-toolchain-20261122'/path;r=json.loads(p.read_text());assert r['status']=='passed';proofs[name]={'path':str(p),'sha256':D(p)}
assert len(resources)==10
assert all(D(p)==h for p,h in inputs.items())
record={'status':'passed','target':'chipyard.GCDHLSRocketConfig','compiler_sha256':summary['compiler_sha256'],'frontend_sha256':sdk['frontend_epochs'][0],'verified_native_sdk_and_resource_cells':10,'platforms':summary['platforms'],'source_and_behavior_proofs':proofs,'resource_audits':resources,'input_sha256':inputs,'scope':'Original single Rocket plus TileLink HLS GCD accelerator on all ten supported platforms. Complete source top+helper resource closure, actual SDK, full original935-definition ChipTop structural proof, original C++/HLS behavior and separate native FAME registered component clock/state proof. The component fixture adds test-only output sampling registers and is not a direct combinational HLS contract. Original older resource-incomplete probe is not counted. Other option axes and the full Chipyard crossbar remain incomplete.','full_matrix_complete':False}
(out/'verification-all-platforms.json').write_text(json.dumps(record,indent=2)+'\n');print('Original HLS all10platform native+SDK+resource closure and source/component proofs verified',flush=True)
