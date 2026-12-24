from pathlib import Path
import json,hashlib,re,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
first=out/'verification.json';record=json.loads(first.read_text());assert record['compile_returncode']==record['reference_returncode']==0
pins=dict(record['input_sha256']);assert all(D(p)==h for p,h in pins.items());rows=[]
for line in (out/'reference.log').read_text().splitlines():
 if line.startswith('EMPTY_CONTROL '):
  _,label,regs,size,address,ids,log0=line.split();rows.append(dict(backend=label,registers=int(regs),region_bytes=int(size),address_bits=int(address),id_bits=int(ids),log2Up_zero=int(log0)))
assert len(rows)==2 and all(r['registers']==0 and r['region_bytes']==2 and r['log2Up_zero']==1 for r in rows)
firtool=root/'.conda-env/riscv-tools/bin/firtool'
for row in rows:
 label=row['backend'];source=out/('source-'+label+'.fir');text=source.read_text();match=re.search(r'^  module MCRFile(?:_\d+)? :\n.*?(?=^  (?:module|extmodule) |\Z)',text,re.M|re.S);assert match
 module=match[0];name=re.search(r'^  module (\w+) :',module)[1];io=next(l for l in module.splitlines() if l.startswith('    output io :'))
 # Preserve every original control operation. A real Bool parent reset resolves
 # the child's abstract Reset, as the complete source host does.
 wrapper='FIRRTL version 1.2.0\ncircuit EmptyControlSourceTop :\n  module EmptyControlSourceTop :\n    input clock : Clock\n    input reset : UInt<1>\n'+io+'\n    inst control of '+name+'\n    control.clock <= clock\n    control.reset <= reset\n    io <= control.io\n\n'
 path=out/('empty-control-'+label+'-v2.fir');path.write_text(wrapper+module);sv=out/('empty-control-'+label+'-v2.sv');cmd=[str(firtool),str(path),'--disable-all-randomization','--strip-debug-info','-o',str(sv)]
 with (out/('firtool-'+label+'-v2.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0
 row.update(lower_command=cmd,lower_returncode=0)
 for p in [source,path,sv,out/('firtool-'+label+'-v2.log')]:pins[str(p)]=D(p)
for p in [Path(__file__),first,firtool,out/'reference.log',out/'scalac.log']:pins[str(p)]=D(p)
assert all(D(p)==h for p,h in pins.items());record.update(status='passed_current_source_zero_register_Cospike_two_byte_control_regions_and_original_MCRFile_lowering',input_sha256=pins,cases=rows,decision='native_CPU_and_FPGA_empty_control_endpoint_and_two_byte_region_required',scope='Fresh complete current Lib.scala/Widget.scala plus original Cospike/Cpp/interface code proves source numRegs0 reserves2bytes on CPU25/ID12 and Vitis12/ID1. Extracted original empty MCRFile control operations unchanged, with Bool reset parent matching real host, lowered through CIRCT. Initial standalone abstract-reset lowering failure retained; wrapper fixes reference harness only. Previous mechanically passing native cells omitted this source control endpoint and do not establish complete source-correct Cospike support. Native empty control/region integration and differential RTL proof remain pending.',full_matrix_complete=False)
(out/'verification-v2.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
