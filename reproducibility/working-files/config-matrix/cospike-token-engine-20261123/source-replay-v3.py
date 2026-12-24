from pathlib import Path
import hashlib,json,os,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent/'source-RTL-v3';out.mkdir(exist_ok=False)
base=root/'.local/config-matrix';load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
focusedpath=out.parent/'focused-verification.json';focused=load(focusedpath);assert focused['returncode']==0 and focused['status']=='passed_native_Cospike_token_layout_IR_and_atomic_rejection_tests'
assert all(digest(p)==h for p,h in focused['input_sha256'].items())
manifest=load(base/'tacit-canonical-frontend-reproduction-20261123/inventory.json');assert digest(manifest['frontend'])==manifest['frontend_sha256']
metadata=load(base/'memory-regions/reference-scalac.json');command=metadata['command'][:];command=command[:command.index('-d')]
scala_cp=command[command.index('-classpath')+1];classes=out/'classes';classes.mkdir()
sources=[root/'generators/firechip/bridgeinterfaces/src/main/scala/TileTraceIO.scala',root/'generators/firechip/bridgeinterfaces/src/main/scala/Cospike.scala',root/'generators/firechip/goldengateimplementations/src/main/scala/CospikeBridge.scala',root/'automation/config_matrix/reference/CospikeReference.scala']
command+=['-d',str(classes)]+list(map(str,sources))
test=root/'sims/firesim/sim/goldengate-circt/test/Transforms/CospikeRTLTest.py';native=root/'.local/goldengate-circt-tests/goldengate-cospike-token-test';firtool=root/'.conda-env/riscv-tools/bin/firtool';verilator=root/'.conda-env/bin/verilator'
pins={str(p):digest(p) for p in sources+[Path(__file__),focusedpath,test,native,firtool,verilator,Path(manifest['frontend']),root/'sims/firesim/sim/goldengate-circt/include/goldengate/CospikeConfig.h',root/'sims/firesim/sim/goldengate-circt/include/goldengate/CospikeTokenEngine.h',root/'sims/firesim/sim/goldengate-circt/lib/Transforms/CospikeTokenEngine.cpp',root/'sims/firesim/sim/goldengate-circt/test/Transforms/HostMemoryCrossbarRTLTest.py']}
pins.update({p:digest(p) for p in scala_cp.split(':')})
record=dict(status='running_source_Cospike_RTL_differential_replays',input_sha256=pins,cases=[],commands=[],scope='Compile complete unmodified current source CospikeBridgeModule and its interface classes into an isolated classdir. Elaborate the real bridge for source/width variants and compare native HostPort/512bit stream every cycle under reset/stalls/exception/cause/interrupt patterns. No production pipeline/driver/streamstorage/native-matrix pass inferred.',full_matrix_complete=False)
p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
env=dict(os.environ);env.update(CXX='/usr/bin/c++',LINK='/usr/bin/c++',PATH='/usr/bin:/bin:'+env.get('PATH',''))
def run(command,path):
 command=list(map(str,command))
 with Path(path).open('w') as log:r=subprocess.run(command,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record['commands'].append(dict(command=command,returncode=r.returncode,log=str(path)))
 save()
 if r.returncode:
  record['status']='failed_source_Cospike_RTL_replay';save();raise RuntimeError(str(path))
save();run(command,out/'scalac.log')
params=[('actual_BOOM3', [3,40,32,64,40,64]),('partial_two_per_beat',[5,39,31,63,39,-1]),('nine_nonbyte_records',[9,39,31,63,39,63]),('partial_four_per_beat',[5,8,8,8,8,-1])]
classpath=str(classes)+':'+scala_cp
for name,values in params:
 directory=out/name;directory.mkdir()
 source=directory/'source.fir';sv=directory/'source.sv';mlir=directory/'native.mlir';native_sv=directory/'native.sv'
 case=dict(name=name,parameters=values,status='running');record['cases'].append(case);save()
 run([command[0],'-Xmx2G','-cp',classpath,'GenerateCospikeReference',source]+values,directory/'elaborate.log')
 run([firtool,source,'--disable-all-randomization','--strip-debug-info','-o',sv],directory/'source-firtool.log')
 run([native,'--emit',mlir]+values,directory/'emit-native.log')
 run([firtool,mlir,'--format=mlir','--disable-all-randomization','--strip-debug-info','-o',native_sv],directory/'native-firtool.log')
 run(['python3',test,'--source-sv',sv,'--native-sv',native_sv,'--verilator',verilator,'--output',directory/'replay'],directory/'replay-launcher.log')
 proof=load(directory/'replay/verification.json');assert proof['status']=='passed_original_source_Cospike_token_engine_RTL_replay'
 assert all(digest(p)==h for p,h in proof['input_sha256'].items())
 for path in [source,sv,mlir,native_sv,directory/'replay/verification.json']:pins[str(path)]=digest(path)
 case.update(status='passed',proof=str(directory/'replay/verification.json'),stdout=proof['stdout']);save();print(name,proof['stdout'].strip(),flush=True)
assert len(record['cases'])==4 and all(x['status']=='passed' for x in record['cases'])
assert all(digest(p)==h for p,h in pins.items())
record['status']='passed_four_original_source_Cospike_token_engine_RTL_replays';save();print(record['status'],flush=True)
