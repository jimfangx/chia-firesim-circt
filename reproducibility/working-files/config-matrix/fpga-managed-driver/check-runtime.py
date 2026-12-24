from pathlib import Path
import json,subprocess,hashlib,datetime,re,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';prefix=sys.argv[1] if len(sys.argv)>1 else 'manual';runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cases=[]
for mode in ['control25','vitis']:
 for directory in sorted((w/(prefix+'-'+mode)).glob('channels*-seed*')):
  expected=json.loads((directory/'expected.json').read_text());checks=f'''static_assert(conf_target.ctrl.id_bits=={expected['controlIDBits']});
static_assert(conf_target.ctrl.addr_bits=={expected['controlAddressBits']});
static_assert(conf_target.ctrl.data_bits==32);
static_assert(conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(conf_target.mem_num_channels=={expected['memoryChannels']});
static_assert(!conf_target.cpu_managed.has_value());
static_assert(conf_target.fpga_managed.has_value() && conf_target.fpga_managed->id_bits==4 && conf_target.fpga_managed->addr_bits==22 && conf_target.fpga_managed->data_bits==512);
static_assert(conf_target.qsfp.data_bits==256 && conf_target.qsfp.num_channels==0);
'''
  config=directory/'runtime-config.cpp';config.write_text('''#include <cstdio>
#include <string_view>
#include "core/config.h"
#define GET_METASIM_INTERFACE_CONFIG
#include "Target.const.h"
'''+checks+'''int main(){for(unsigned char ch:std::string_view(conf_target.target_name))std::printf("%02x",unsigned(ch));std::puts("");}
''')
  constructors=directory/'runtime-constructors.cpp';constructors.write_text('''#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "Target.const.h"
#include "Target.const.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "Target.const.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "Target.const.h"
'''+checks+'''void construct(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args){
#define GET_CORE_CONSTRUCTOR
#include "Target.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "Target.const.h"
#undef GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "Target.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
''')
  includes=['-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include')];commands=[['/usr/bin/c++','-std=c++17','-fsyntax-only',*includes,str(constructors)],['/usr/bin/c++','-std=c++17',*includes,str(config),'-o',str(directory/'runtime-config')]]
  for i,cmd in enumerate(commands):
   with (directory/('runtime-build-'+str(i)+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   assert not p.returncode,(directory/('runtime-build-'+str(i)+'.log')).read_text()[-6000:]
  digest=sha(directory/'runtime-config');target=subprocess.check_output([str(directory/'runtime-config')],text=True).strip();assert target==expected['target'].encode().hex();assert sha(directory/'runtime-config')==digest
  macros=re.findall(r'^'+re.escape(chr(96))+r'define ([A-Z][A-Z0-9_]*) ([0-9]+)$',(directory/'Target.const.vh').read_text(),re.M);actual={k:int(v) for k,v in macros};assert len(actual)==len(macros)
  wanted={'CTRL_ID_BITS':expected['controlIDBits'],'CTRL_ADDR_BITS':expected['controlAddressBits'],'CTRL_DATA_BITS':32,'MEM_ID_BITS':16,'MEM_ADDR_BITS':34,'MEM_DATA_BITS':64,'FPGA_MANAGED_AXI4_ID_BITS':4,'FPGA_MANAGED_AXI4_ADDR_BITS':22,'FPGA_MANAGED_AXI4_DATA_BITS':512,'FPGA_MANAGED_AXI4_PRESENT':1,'QSFP_DATA_BITS':256}
  wanted.update({'MEM_HAS_CHANNEL'+str(i):1 for i in range(expected['memoryChannels'])});assert actual==wanted
  cases.append({'directory':str(directory),'commands':commands,'runtime_config_sha256':digest,'target_hex':target,'header_sha256':{str(p):sha(p) for p in directory.glob('Target.*')},'source_sha256':{str(p):sha(p) for p in [constructors,config]}});print(prefix,mode,directory.name,'twelve actual SDK constructor kinds in real runtime phase order; config/macros/escaped target pass',flush=True)
assert len(cases)==10,len(cases)
(w/(prefix+'-runtime.json')).write_text(json.dumps({'passed':True,'cases':cases,'case_count':10,'widget_kinds':12,'scope':'Published header compiles against actual runtime declarations in entry.cc phase order, with no external decoder sidecar. TargetConfig executables validate geometry and exact escaped literal names. Bridge drivers themselves are not executed.','completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
