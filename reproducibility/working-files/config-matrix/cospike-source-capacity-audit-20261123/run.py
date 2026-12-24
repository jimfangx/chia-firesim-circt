from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
receipts={name:base/'cospike-other-platform-baselines-20261123'/name/'verification.json' for name in ['nitefury','vcu118']}
rows={name:load(p) for name,p in receipts.items()}
for name,row in rows.items():
 assert row['status']=='failed_native_original_Cospike_production' and row['native_returncode']==1
 assert any('LoadMem allocation exceeds physical host memory capacity' in l for l in row['error_lines'])
inputs=Path(rows['nitefury']['command'][1]).parent
for row in rows.values():
 for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']:assert D(inputs/n)==row['input_sha256'][str(inputs/n)]
constructors=[a['widgetConstructorKey'] for a in load(inputs/'FireSim.anno.json') if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];assert len(constructors)==1
actual=[dict(name=c['memoryRegionName'],bits=c['axi4Widths']['addrBits'],sets=[[a['base'],a['mask']] for a in c['axi4Edge']['address']]) for c in constructors]
cases=[dict(name='original_Cospike_Nitefury_1GiB',host_bits=30,constructors=actual),dict(name='original_Cospike_VCU118_4GiB',host_bits=32,constructors=actual),dict(name='same_original_Cospike_16GiB_boundary',host_bits=34,constructors=actual),dict(name='same_original_Cospike_F2_64GiB',host_bits=36,constructors=actual),dict(name='synthetic_Nitefury_exact_capacity',host_bits=30,constructors=[dict(name='control',bits=32,sets=[[0x80000000,0x3fffffff]])]),dict(name='synthetic_VCU118_exact_capacity',host_bits=32,constructors=[dict(name='control',bits=33,sets=[[0x80000000,0x7fffffff],[0x100000000,0x7fffffff]])])]
casepath=out/'cases.json';casepath.write_text(json.dumps(dict(cases=cases),indent=2)+'\n')
metadata=load(base/'memory-regions/reference-scalac.json');assert metadata['returncode']==0
query=out/'CospikePlatformMemoryParameters.scala';query.write_text('object CospikePlatformMemoryParameters extends App {\n import midas.core._\n for ((name,p) <- Seq("nitefury" -> new firesim.configs.BaseNitefuryConfig,\n                     "vcu118" -> new firesim.configs.BaseXilinxVCU118Config,\n                     "f2" -> new firesim.configs.BaseF2Config)) {\n  val bytes=p(HostMemChannelKey).size;val channels=p(HostMemNumChannels)\n  println(s"PLATFORM_MEMORY $name $bytes $channels ${bytes*channels}")\n }\n}\n')
pins={str(p):D(p) for p in [Path(__file__),casepath,query,*receipts.values(),base/'memory-regions/reference-scalac.json']}
for n,h in metadata['source_sha256'].items():assert D(root/n)==h;pins[str(root/n)]=h
classes=out/'classes';classes.mkdir(exist_ok=False);command=list(metadata['command']);command[command.index('-d')+1]=str(classes)
for n in ['midas/Config.scala','configs/CompilerConfigs.scala','configs/FASEDTargetConfigs.scala']:
 p=root/'sims/firesim/sim/midas/src/main/scala'/n;command.append(str(p));pins[str(p)]=D(p)
command.append(str(query));cp=command[command.index('-classpath')+1]
for p in cp.split(':'):pins[p]=D(p)
for n in ['FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json']:pins[str(inputs/n)]=D(inputs/n)
record=dict(status='running_current_source_Cospike_capacity_reference',input_sha256=pins,compile_command=command,scope='Exact original16GiB BOOM Cospike target and FASED address sets; classify two actual native capacity rejections against fresh complete current Scala platform configs and original host DRAM allocator. Same original target at16/64GiB and synthetic1/4GiB boundary controls. No target shrink, successful original compilation on rejected platforms, broader exclusion, runtime/FPGA/options/fullmatrix claim.',full_matrix_complete=False)
p=out/'verification.json'
def save():
 assert all(D(p)==h for p,h in pins.items());p.write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'scalac.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
classpath=str(classes)+':'+cp;querycmd=[command[0],'-Xmx1G','-cp',classpath,'CospikePlatformMemoryParameters'];r=subprocess.run(querycmd,cwd=root,capture_output=True,text=True);(out/'platform-parameters.log').write_text(r.stdout+r.stderr);assert r.returncode==0
parameters={}
for line in r.stdout.splitlines():
 if line.startswith('PLATFORM_MEMORY '):
  _,name,size,channels,total=line.split();parameters[name]=dict(bytes_per_channel=int(size),channels=int(channels),total_bytes=int(total))
assert parameters['nitefury']['total_bytes']==1<<30 and parameters['vcu118']['total_bytes']==1<<32 and parameters['f2']['total_bytes']==1<<36
oraclepath=out/'oracle.json';oraclecmd=[command[0],'-Xmx2G','-cp',classpath,'GenerateHostMemoryAllocationReference',str(casepath),str(oraclepath)]
with (out/'reference.log').open('w') as log:r=subprocess.run(oraclecmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
oracle=load(oraclepath);assert [c['passed'] for c in oracle]==[False,False,True,True,True,True]
assert oracle[2]['total_bytes']==oracle[3]['total_bytes']==1<<34
assert 'Total requested DRAM of 17179869184B, exceeds host capacity of 1073741824B' in oracle[0]['error']
assert 'Total requested DRAM of 17179869184B, exceeds host capacity of 4294967296B' in oracle[1]['error']
test=root/'.local/goldengate-circt-tests/goldengate-host-memory-allocation-test';r=subprocess.run([str(test),str(oraclepath)],cwd=root,capture_output=True,text=True);(out/'native-allocation-test.log').write_text(r.stdout+r.stderr);assert r.returncode==0
for p in [oraclepath,test,out/'platform-parameters.log',out/'reference.log',out/'native-allocation-test.log']:pins[str(p)]=D(p)
record.update(status='passed_current_source_original_Cospike_Nitefury_VCU118_capacity_rejections_and_boundary_controls',decision='source_platform_capacity_incompatible',unchanged_target_requested_bytes=1<<34,original_platform_parameters=parameters,original_source_oracle=oracle,source_and_native_rejections_agree=True,native_allocator_test_returncode=0,parameter_command=querycmd,original_allocator_command=oraclecmd);save();print(record['status'],flush=True)
