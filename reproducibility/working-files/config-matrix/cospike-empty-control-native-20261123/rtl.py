from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
r=subprocess.run(['python3',str(out/'focused.py'),'v1'],cwd=root);assert r.returncode==0
source=base/'cospike-empty-control-source-20261123/verification-v2.json';parent=load(source);assert parent['status']=='passed_current_source_zero_register_Cospike_two_byte_control_regions_and_original_MCRFile_lowering'
assert all(D(p)==h for p,h in parent['input_sha256'].items())
test=root/'.local/goldengate-circt-tests/goldengate-cospike-empty-control-test';firtool=root/'.conda-env/riscv-tools/bin/firtool';script=root/'sims/firesim/sim/goldengate-circt/test/Transforms/CospikeEmptyControlRTLTest.py';pins={str(p):D(p) for p in [Path(__file__),source,test,firtool,script]};record=dict(status='running_source_native_Cospike_empty_control_RTL_comparison',input_sha256=pins,cases=[],full_matrix_complete=False)
p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
def run(cmd,log):
 with Path(log).open('w') as f:r=subprocess.run(list(map(str,cmd)),cwd=root,stdout=f,stderr=subprocess.STDOUT)
 assert r.returncode==0,str(log)
save()
for label,address,ids in [('cpu',25,12),('vitis',12,1)]:
 mlir=out/(label+'.mlir');sv=out/(label+'.sv');run([test,'--emit',mlir,address,ids],out/(label+'-export.log'));run([firtool,mlir,'--format=mlir','--disable-all-randomization','--strip-debug-info','-o',sv],out/(label+'-firtool.log'))
 compare=out/('RTL-'+label);run(['python3',script,'--source',base/('cospike-empty-control-source-20261123/empty-control-'+label+'-v2.sv'),'--native',sv,'--verilator',root/'.conda-env/bin/verilator','--output',compare],out/(label+'-compare.log'))
 proof=load(compare/'verification.json');assert proof['status']=='passed_every_original_source_native_empty_control_output_cycle' and proof['cycles']==64000
 pins.update(proof['input_sha256']);pins[str(compare/'verification.json')]=D(compare/'verification.json');pins[str(mlir)]=D(mlir)
 record['cases'].append(dict(backend=label,address_bits=address,id_bits=ids,cycles=proof['cycles'],all_outputs_compared=proof['compared_outputs'],status='passed'));save();print(label,'source/native empty control64000cycles passed',flush=True)
assert all(D(p)==h for p,h in pins.items());record.update(status='passed_complete_current_source_native_Cospike_empty_control_128000_RTL_cycles',total_cycles=128000,scope='Original current full Lib.scala and Cospike zero-register source vs native shared MCR adapter empty case, CPU25/ID12 and Vitis12/ID1. All lowered physical outputs compared every low/high clock edge under identical CIRCT invalid lowering and Verilator X policy; random independent AW/W/AR and response readiness plus repeated reset. Source2byte geometry and atomic native construction tests passed. Actual region/control routing, validators and full original target replay remain required before source-correct platform support.',full_matrix_complete=False);save();print(record['status'],flush=True)
