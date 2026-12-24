from pathlib import Path
import hashlib,json,os,re,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
metadata=load(base/'memory-regions/reference-scalac.json');command=metadata['command'][:];command=command[:command.index('-d')]
cp=command[command.index('-classpath')+1];classes=out/'classes';classes.mkdir(exist_ok=False)
sources=[root/p for p in ['sims/firesim/sim/firesim-lib/src/main/scala/bridgeutils/CppGeneration.scala','sims/firesim/sim/midas/src/main/scala/midas/widgets/Widget.scala','generators/firechip/bridgeinterfaces/src/main/scala/TileTraceIO.scala','generators/firechip/bridgeinterfaces/src/main/scala/Cospike.scala','generators/firechip/goldengateimplementations/src/main/scala/CospikeBridge.scala','automation/config_matrix/reference/CospikeHeaderReference.scala']]
command+=['-d',str(classes)]+list(map(str,sources))
native=root/'.local/goldengate-circt-tests/goldengate-cospike-header-test';driver=root/'generators/firechip/bridgestubs/src/main/cc/bridges/cospike.h';probe=root/'automation/config_matrix/reference/SDKHeaderProbe.cc'
pins={str(p):digest(p) for p in sources+[Path(__file__),native,driver,probe,root/'sims/firesim/sim/midas/src/main/cc/entry.cc',root/'sims/firesim/sim/goldengate-circt/lib/Support/CospikeHeader.cpp',root/'sims/firesim/sim/goldengate-circt/include/goldengate/CospikeHeader.h',root/'sims/firesim/sim/goldengate-circt/include/goldengate/CospikeConfig.h']}
pins.update({p:digest(p) for p in cp.split(':')});record=dict(status='running_original_source_Cospike_driver_ABI_comparison',input_sha256=pins,cases=[],commands=[],scope='Compile original current Cospike host implementation/interfaces and current Widget/CppGeneration source. Compare each real generated constructor with native rendering by compiling against the real SDK and executing typed argument capture using its exact constructor signature. Pure ABI renderer only; live IR binding validation, production pipeline and target/platform/options/runtime/FPGA remain separate.',full_matrix_complete=False)
p=out/'source-verification.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
def run(cmd,log):
 cmd=list(map(str,cmd))
 with Path(log).open('w') as f:r=subprocess.run(cmd,cwd=root,stdout=f,stderr=subprocess.STDOUT)
 record['commands'].append(dict(command=cmd,returncode=r.returncode,log=str(log)));save()
 if r.returncode:record['status']='failed_source_Cospike_driver_ABI_comparison';save();raise RuntimeError(str(log))
save();run(command,out/'scalac.log')
header=driver.read_text();signature=re.search(r'  cospike_t\((.*?)\);',header,re.S)[1];params=signature.split(',');assert len(params)==25
capture=[]
for i,arg in enumerate(params):
 if i in [0,1,3]:continue
 name=re.search(r'([A-Za-z_]\w*)\s*$',arg)[1]
 value='std::quoted('+name+')' if 'const char' in arg else name
 capture.append('std::cout << '+value+' << "\\n";')
mock='''#include <cstdint>
#include <iostream>
#include <iomanip>
#include <vector>
#include <string>
struct simif_t {}; struct StreamEngine {};
struct cospike_t { cospike_t('''+signature+''') {\n'''+ '\n'.join(capture)+'''\n} };
struct registry_t { StreamEngine engine; StreamEngine *get_stream_engine(){return &engine;} void add_widget(cospike_t*p){delete p;} };
int main(){simif_t simif;registry_t registry;std::vector<std::string> args;
#define GET_BRIDGE_CONSTRUCTOR
#include "GENERATED"
#undef GET_BRIDGE_CONSTRUCTOR
}
'''
for variant in range(3):
 directory=out/('case'+str(variant));directory.mkdir();case=dict(variant=variant,status='running');record['cases'].append(case);save()
 source=directory/'source.h';generated=directory/'native.h'
 run([command[0],'-Xmx2G','-cp',str(classes)+':'+cp,'GenerateCospikeHeaderReference',source,variant],directory/'elaborate.log')
 run([native,'--emit',generated,variant],directory/'native.log')
 outputs=[]
 for label,h in [('source',source),('native',generated)]:
  sdkdir=directory/(label+'-SDK');sdkdir.mkdir();shutil.copy2(h,sdkdir/'FireSim-generated.const.h')
  run(['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(sdkdir),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),probe],directory/(label+'-SDK.log'))
  cpp=directory/(label+'-capture.cpp');cpp.write_text(mock.replace('GENERATED',h.name));exe=directory/(label+'-capture')
  run(['/usr/bin/c++','-std=c++17',cpp,'-o',exe],directory/(label+'-capture-build.log'))
  output=directory/(label+'-values.txt');run([exe],output);outputs.append(output.read_bytes())
 assert outputs[0]==outputs[1],'Source/native Cospike driver argument mismatch'
 for h in [source,generated,directory/'source-values.txt',directory/'native-values.txt']:pins[str(h)]=digest(h)
 case.update(status='passed',typed_driver_fields=22,source_and_native_SDK_returncode=0,source_and_native_values_identical=True);save();print('Cospike driver ABI variant',variant,'passed original source, real SDK and all typed values',flush=True)
assert all(digest(p)==h for p,h in pins.items());record['status']='passed_three_original_source_Cospike_driver_ABI_SDK_and_typed_value_comparisons';save();print(record['status'],flush=True)
