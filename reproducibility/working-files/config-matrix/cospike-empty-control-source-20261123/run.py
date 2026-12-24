from pathlib import Path
import hashlib,json,re,subprocess
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
meta=load(base/'memory-regions/reference-scalac.json');command=list(meta['command']);command=command[:command.index('-d')];cp=command[command.index('-classpath')+1]
source=[root/n for n in ['sims/firesim/sim/midas/src/main/scala/midas/widgets/Lib.scala','sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala','sims/firesim/sim/firesim-lib/src/main/scala/bridgeutils/CppGeneration.scala','generators/firechip/bridgeinterfaces/src/main/scala/TileTraceIO.scala','generators/firechip/bridgeinterfaces/src/main/scala/Cospike.scala','generators/firechip/goldengateimplementations/src/main/scala/CospikeBridge.scala']]+[out/'CospikeEmptyControlReference.scala']
classes=out/'classes';classes.mkdir(exist_ok=False);command+=['-d',str(classes)]+list(map(str,source))
pins={str(p):D(p) for p in [Path(__file__),*source,*map(Path,cp.split(':'))]};record=dict(status='running_complete_current_source_Cospike_empty_control_reference',input_sha256=pins,compile_command=command,full_matrix_complete=False)
p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'scalac.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(compile_returncode=r.returncode);save();assert r.returncode==0
cmd=[command[0],'-Xmx2G','-cp',str(classes)+':'+cp,'CospikeEmptyControlReference',str(out)]
with (out/'reference.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(reference_command=cmd,reference_returncode=r.returncode);save();assert r.returncode==0
rows=[]
for line in (out/'reference.log').read_text().splitlines():
 if line.startswith('EMPTY_CONTROL '):
  _,label,regs,bytes_,address,ids,log0=line.split();rows.append(dict(backend=label,registers=int(regs),region_bytes=int(bytes_),address_bits=int(address),id_bits=int(ids),log2Up_zero=int(log0)))
assert len(rows)==2 and all(row['registers']==0 and row['region_bytes']==2 and row['log2Up_zero']==1 for row in rows)
firtool=root/'.conda-env/riscv-tools/bin/firtool'
for row in rows:
 label=row['backend'];text=(out/('source-'+label+'.fir')).read_text();match=re.search(r'^  module MCRFile(?:_\d+)? :\n.*?(?=^  (?:module|extmodule) |\Z)',text,re.M|re.S);assert match
 module=match[0];name=re.search(r'^  module (\w+) :',module)[1];standalone=out/('empty-control-'+label+'.fir');standalone.write_text('FIRRTL version 1.2.0\ncircuit '+name+' :\n'+module)
 sv=out/('empty-control-'+label+'.sv');lower=[str(firtool),str(standalone),'--disable-all-randomization','--strip-debug-info','-o',str(sv)]
 with (out/('firtool-'+label+'.log')).open('w') as log:r=subprocess.run(lower,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 row.update(lower_command=lower,lower_returncode=r.returncode);save();assert r.returncode==0
 for p in [out/('source-'+label+'.fir'),standalone,sv]:pins[str(p)]=D(p)
for p in [firtool,out/'scalac.log',out/'reference.log']:pins[str(p)]=D(p)
assert all(D(p)==h for p,h in pins.items());record.update(status='passed_current_source_zero_register_Cospike_two_byte_control_regions_and_original_MCRFile_lowering',cases=rows,decision='native_CPU_and_FPGA_control_endpoint_and_region_integration_required',scope='Fresh complete current Lib.scala and Widget.scala plus original Cospike/interface/Cpp generation, CPU25/ID12 and Vitis12/ID1. Actual source numRegs0 still reserves2bytes and elaborates empty MCRFile. Extract and lower original source empty MCR controls without replacing their logic. This identifies an unimplemented source contract in previous mechanically passing compiler cells; native control transport/region binding and differential RTL tests remain required. No original target/platform/global matrix correctness completion claim.');save();print(record['status'],flush=True)
