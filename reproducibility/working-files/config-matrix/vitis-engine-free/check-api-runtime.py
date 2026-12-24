from pathlib import Path
import json,hashlib,subprocess,datetime,shlex,sys
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';prefix=sys.argv[1];proof=json.loads((w/(prefix+'.json')).read_text());assert proof['passed'] and proof['publicationCases']==6;cases=[]
for channels in [1,2,4]:
 for seed in [0,1]:
  header=w/(prefix+'.json-mem'+str(channels)+'-seed'+str(seed)+'.const.h');assert header.exists();source=header.with_suffix('.cpp');dep=header.with_suffix('.d');source.write_text('''#include <cstddef>
#include <cstdint>
#include <string_view>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "'''+header.name+'''"
#include "'''+header.name+'''"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "'''+header.name+'''"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "'''+header.name+'''"
static_assert(conf_target.ctrl.id_bits==1 && conf_target.ctrl.addr_bits==12 && conf_target.ctrl.data_bits==32);
static_assert(conf_target.mem_num_channels=='''+str(channels)+''' && conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(!conf_target.cpu_managed.has_value() && !conf_target.fpga_managed.has_value());
static_assert(conf_target.qsfp.data_bits==256 && conf_target.qsfp.num_channels==0);
static_assert(std::string_view(conf_target.target_name)=="~Literal|Original>name");
void instantiate(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args) {
#define GET_CORE_CONSTRUCTOR
#include "'''+header.name+'''"
#undef GET_CORE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "'''+header.name+'''"
#undef GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "'''+header.name+'''"
#undef GET_BRIDGE_CONSTRUCTOR
}
''');cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include'),str(source)];p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);log=source.with_suffix('.log');log.write_text(p.stdout);assert not p.returncode,p.stdout[-4000:]
  text=dep.read_text().replace('\\\n',' ');headers={str(Path(p).resolve()):sha(Path(p)) for p in shlex.split(text.split(':',1)[1])};cases.append({'header':str(header),'header_sha256':sha(header),'memory_channels':channels,'seed':seed,'command':cmd,'returncode':p.returncode,'source_sha256':sha(source),'runtime_header_sha256':headers,'dependency_sha256':sha(dep)});print(prefix,'No-engine SDK',channels,'memory ports, seed',seed,'passed',flush=True)
(w/(prefix+'-runtime.json')).write_text(json.dumps({'passed':True,'cases':cases,'case_count':len(cases),'scope':'Actual runtime constructors, interface geometry and literal target identity of engine-free publication, memory counts1/2/4 and absent/empty seeds. Physical Vitis whole compiles use one actual memory port.','completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
