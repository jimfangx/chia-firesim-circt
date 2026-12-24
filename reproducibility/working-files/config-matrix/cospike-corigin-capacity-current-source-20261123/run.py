from pathlib import Path
import json,hashlib,subprocess,shutil
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
parent=base/'cospike-source-capacity-audit-20261123/verification-v2.json';prior=load(parent);assert prior['source_and_native_rejections_agree'];assert all(D(p)==h for p,h in prior['input_sha256'].items())
native=base/'cospike-other-platform-baselines-20261123/corigin/verification.json';row=load(native);assert row['status']=='failed_native_original_Cospike_production' and row['native_returncode']==1 and any('LoadMem allocation exceeds physical host memory capacity' in l for l in row['error_lines'])
old=load(base/'cospike-source-capacity-audit-20261123/verification.json');oldcmd=old['compile_command'];oldclasses=base/'cospike-source-capacity-audit-20261123/classes';cp=str(oldclasses)+':'+oldcmd[oldcmd.index('-classpath')+1]
query=out/'QueryCorigineCospikeCapacity.scala';classes=out/'classes';classes.mkdir(exist_ok=False);command=oldcmd[:oldcmd.index('scala.tools.nsc.Main')+1]+['-classpath',cp,'-d',str(classes),str(query)]
pins={str(p):D(p) for p in [Path(__file__),parent,native,query,*oldclasses.rglob('*.class')]};pins.update(old['input_sha256'])
record=dict(status='running_original_Cospike_Corigine_capacity_reference',input_sha256=pins,compile_command=command,full_matrix_complete=False);p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
with (out/'scalac.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
runtime=str(classes)+':'+cp;querycmd=[command[0],'-Xmx1G','-cp',runtime,'QueryCorigineCospikeCapacity'];r=subprocess.run(querycmd,cwd=root,capture_output=True,text=True);(out/'parameters.log').write_text(r.stdout+r.stderr);assert r.returncode==0
line=next(l for l in r.stdout.splitlines() if l.startswith('CORIGINE_CAPACITY '));_,size,channels,total=line.split();assert (int(size),int(channels),int(total))==(1<<33,1,1<<33)
actual=prior['original_source_oracle'][0]['input']['constructors'];cases=[dict(name='actual_original_Cospike_Corigine8GiB',host_bits=33,constructors=actual),dict(name='same_actual_original_Cospike16GiB_boundary',host_bits=34,constructors=actual),dict(name='synthetic_Corigine8GiB_exact_capacity_control',host_bits=33,constructors=[dict(name='control',bits=33,sets=[[0,(1<<33)-1]])])]
casepath=out/'cases.json';casepath.write_text(json.dumps(dict(cases=cases),indent=2)+'\n');oraclepath=out/'oracle.json';cmd=[command[0],'-Xmx2G','-cp',runtime,'GenerateHostMemoryAllocationReference',str(casepath),str(oraclepath)]
with (out/'reference.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0
oracle=load(oraclepath);assert [r['passed'] for r in oracle]==[False,True,True] and oracle[1]['total_bytes']==1<<34 and oracle[2]['total_bytes']==1<<33
assert 'Total requested DRAM of 17179869184B, exceeds host capacity of 8589934592B' in oracle[0]['error']
radiance=base/'radiance-nitefury-capacity-current-source-v2-20261123/oracle.json';combined=out/'combined-native-oracle.json';combined.write_text(json.dumps(load(radiance)+oracle,indent=2)+'\n');test=root/'.local/goldengate-circt-tests/goldengate-host-memory-allocation-test';r=subprocess.run([str(test),str(combined)],cwd=root,capture_output=True,text=True);(out/'native-allocation.log').write_text(r.stdout+r.stderr);assert r.returncode==0
for f in [casepath,oraclepath,radiance,combined,test,out/'parameters.log',out/'reference.log',out/'native-allocation.log',out/'scalac.log']:pins[str(f)]=D(f)
assert all(D(p)==h for p,h in pins.items());record.update(status='passed_current_source_original_Cospike_Corigine8GiB_capacity_rejection_and_boundary_controls',input_sha256=pins,original_platform_parameters=dict(bytes_per_channel=int(size),channels=int(channels),total_bytes=int(total)),unchanged_target_requested_bytes=1<<34,original_source_oracle=oracle,native_allocator_test_returncode=0,source_and_native_rejections_agree=True,decision='source_platform_capacity_incompatible',scope='Original16GiB BOOM Cospike target, actual native capacity rejection, exact current source BaseCorigineMimicTurboGTConfig resolved parameters8GiB with one channel. Reuses immutable complete current Config/CompilerConfigs/FPGATop source classes from parent proof, pins all bytecode and sources, compiles new query independently. Original source allocator rejects unchanged target at8GiB and accepts at16GiB; synthetic8GiB boundary control accepts; canonical native allocation helper agrees on combined7case oracle including original Radiance malformed-metadata fixture. No target shrinking, success on incompatible cell, global target exclusion, runtime/FPGA/options/fullmatrix claim.');save();print(record['status'],flush=True)
