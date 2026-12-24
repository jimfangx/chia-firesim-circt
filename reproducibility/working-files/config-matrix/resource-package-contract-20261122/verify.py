from pathlib import Path
import sys,json,subprocess,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;tools=root/'.local/config-matrix/resource-publisher-integration-20261122/tools';sys.path.insert(0,str(tools));import publication_resources as revised
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();j=json.loads((out/'published/FireSim-generated.resource-payload.json').read_text());assert j['verilog_units_in_publication_order']==['zz_base_pkg.sv','aa_pkg.sv','header_bb.sv'];assert j['separate_c_cpp_units']==['helper.cpp'];assert j['auxiliary_resources']==['custom.mems.conf'];assert all(D(out/'published'/n)==h for n,h in j['outputs'].items());driver=out/'driver.cpp';driver.write_text('#include "VHeaderProbe.h"\n#include "verilated.h"\nextern int source_value();\nint main(){VHeaderProbe m;if(source_value()!=8)return 1;for(unsigned i=0;i<256;++i){m.I=i;m.eval();if(m.O!=((i+8)&255))return 2;}m.final();return 0;}\n');cmd=[str(root/'.conda-env/bin/verilator'),'--cc','--exe','--build','--build-jobs','1','--top-module','HeaderProbe','-Wno-fatal','-I'+str(out/'published'),'--Mdir',str(out/'model'),'-o',str(out/'consumer'),str(out/'published/FireSim-generated.sv'),str(out/'published/helper.cpp'),str(driver)]
with (out/'build.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0,(out/'build.log').read_text()[-1600:];r=subprocess.run([str(out/'consumer')],cwd=root);assert r.returncode==0
# Same real exported resources with original ordering fail before package users.
unsorted=out/'unsorted.sv'
with unsorted.open('wb') as stream:
 stream.write((out/'candidate/FireSim-generated.sv').read_bytes())
 for n in j['verilog_units_in_original_order']:stream.write((out/'candidate'/n).read_bytes());stream.write(b'\n')
negative=[str(root/'.conda-env/bin/verilator'),'--lint-only','--top-module','HeaderProbe','-Wno-fatal','-I'+str(out/'published'),str(unsorted)];r=subprocess.run(negative,cwd=root,capture_output=True,text=True);(out/'unsorted.log').write_text(r.stdout+r.stderr);assert r.returncode!=0 and 'PKGNODECL' in r.stderr
# Reject a real package cycle rather than silently discard a source unit.
cycle=out/'cycle';cycle.mkdir();a=cycle/'a.sv';b=cycle/'b.sv';a.write_text('package a; localparam int A=b::B; endpackage\n');b.write_text('package b; localparam int B=a::A; endpackage\n')
try:revised.order_verilog([a,b])
except ValueError as e:assert 'Cyclic' in str(e)
else:raise AssertionError('Package cycle accepted')
record={'status':'passed_actual_native_package_order_and_mixed_source_consumer','tool_sha256':D(revised.__file__),'driver_sha256':D(__file__),'payload_receipt_sha256':D(out/'published/FireSim-generated.resource-payload.json'),'consumer_command':cmd,'all256_input_values_match_original_plus8':True,'actual_C++_resource_linked_and_executed':True,'old_order_rejected_PKGNODECL':True,'package_cycle_rejected':True,'scope':'Actual native export with nested package dependencies, quoted/comment package-like strings, SV headers, C++/header resources and a real Vortex memory-config asset. Preserve all bodies; require dependency order, all input values and separate C++ linking. Not whole Radiance or normal production integration.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
