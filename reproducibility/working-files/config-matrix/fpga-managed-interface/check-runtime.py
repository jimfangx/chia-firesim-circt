from pathlib import Path
import datetime,hashlib,json,re,subprocess,sys
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-interface';prefix=sys.argv[1] if len(sys.argv)>1 else 'official';assert prefix in ['manual','official'];runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cases=[]
for mode in ['control25','vitis']:
 for channels in [1,2,4]:
  directory=w/(prefix+'-'+mode+'-'+str(channels));expected=json.loads((directory/'expected.json').read_text());assert expected['memoryChannels']==channels
  checks=[('ctrl.id_bits','controlIDBits'),('ctrl.addr_bits','controlAddressBits'),('mem.id_bits','memoryIDBits'),('mem.addr_bits','memoryAddressBits'),('mem.data_bits','memoryDataBits'),('mem_num_channels','memoryChannels'),('fpga_managed->id_bits','fpgaIDBits'),('fpga_managed->addr_bits','fpgaAddressBits'),('fpga_managed->data_bits','fpgaDataBits')]
  assertions='\n'.join('static_assert(conf_target.'+field+' == '+str(expected[key])+');' for field,key in checks)+'\nstatic_assert(!conf_target.cpu_managed.has_value());\nstatic_assert(conf_target.fpga_managed.has_value());\nstatic_assert(conf_target.ctrl.data_bits==32);\nstatic_assert(conf_target.qsfp.data_bits==256 && conf_target.qsfp.num_channels==0);\n'
  config=directory/'runtime-config.cpp';config.write_text('''#include <cstdio>
#include <string_view>
#include "core/config.h"
#define GET_METASIM_INTERFACE_CONFIG
#include "interface.const.h"
'''+assertions+'''int main(){for(unsigned char ch:std::string_view(conf_target.target_name))std::printf("%02x",unsigned(ch));std::puts("");}
''')
  source=directory/'runtime-constructors.cpp';source.write_text('''#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "drivers.all.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "drivers.all.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "drivers.all.h"
'''+assertions+'''void construct(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args) {
#define GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "drivers.all.h"
}
''')
  include=['-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include')];commands=[['/usr/bin/c++','-std=c++17','-fsyntax-only',*include,str(source)],['/usr/bin/c++','-std=c++17',*include,str(config),'-o',str(directory/'runtime-config')]]
  for i,cmd in enumerate(commands):
   with (directory/('runtime-build-'+str(i)+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
   assert p.returncode==0,(directory/('runtime-build-'+str(i)+'.log')).read_text()[-4500:]
  binary=sha(directory/'runtime-config');result=subprocess.check_output([str(directory/'runtime-config')],text=True).strip();assert result==expected['target'].encode().hex(),(mode,channels,result);assert sha(directory/'runtime-config')==binary
  macros=re.findall(r'^`define ([A-Z][A-Z0-9_]*) ([0-9]+)$',(directory/'interface.const.vh').read_text(),re.M);assert len(dict(macros))==len(macros);macros={k:int(v) for k,v in macros};wanted={'CTRL_ID_BITS':expected['controlIDBits'],'CTRL_ADDR_BITS':expected['controlAddressBits'],'CTRL_DATA_BITS':32,'FPGA_MANAGED_AXI4_ID_BITS':4,'FPGA_MANAGED_AXI4_ADDR_BITS':22,'FPGA_MANAGED_AXI4_DATA_BITS':512,'FPGA_MANAGED_AXI4_PRESENT':1,'MEM_ID_BITS':16,'MEM_ADDR_BITS':34,'MEM_DATA_BITS':64,'QSFP_DATA_BITS':256};wanted.update({'MEM_HAS_CHANNEL'+str(i):1 for i in range(channels)});assert macros==wanted,(macros,wanted)
  parent=r/'.local/config-matrix/fpga-managed-shell';pairs={'engine.const.h':parent/'official-vitis-banks.engine.const.h','widgets.const.h':parent/'official-vitis-memory.drivers.h','print.const.h':parent/'official-vitis-streams.print.const.h','trace.const.h':parent/'official-vitis-streams.trace.const.h','print-bridge-decoders.h':parent/'official-vitis-streams.decoders.h'}
  for name,other in pairs.items():assert (directory/name).read_bytes()==other.read_bytes(),directory/name
  cases.append(dict(case=str(directory),commands=commands,config_binary_sha256=binary,target_hex=result,header_sha256={str(p):sha(p) for p in directory.iterdir() if p.suffix in ['.h','.vh']},source_sha256={str(p):sha(p) for p in [config,source]},driver_fragments_byte_identical_to_parent=True));print(prefix,mode,channels,'actual SDK configuration, twelve constructor kinds, macros and escaped target passed',flush=True)
headers=[runtime/'core'/name for name in ['config.h','widget_registry.h','widget.h','simif.h','bridge_driver.h','stream_engine.h']]+[runtime/'bridges'/name for name in ['master.h','clock.h','reset_pulse.h','peek_poke.h','loadmem.h','fased_memory_timing_model.h','fpga_managed_stream.h','synthesized_prints.h']]+[bridges/'bridges'/name for name in ['uart.h','blockdev.h','tsibridge.h','tracerv.h']]
proof=dict(passed=True,scope='Six generated interface configurations execute against actual TargetConfig/AXI4Config declarations with compile-time geometry checks and runtime escaped-name checks. All twelve actual runtime constructor kinds type-check together using those generated configurations. Drivers/FPGA transport are not executed.',cases=cases,case_count=len(cases),widget_kinds=12,runtime_header_sha256={str(p):sha(p) for p in headers},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/(prefix+'-runtime-verification.json')).write_text(json.dumps(proof,indent=2)+'\n')
