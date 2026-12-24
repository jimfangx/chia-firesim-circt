from pathlib import Path
import datetime, hashlib, json, subprocess, sys
r = Path.cwd()
w = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else r / '.local/config-matrix/fpga-managed-trace-header'
runtime = r / 'sims/firesim/sim/midas/src/main/cc'
bridges = r / 'generators/firechip/bridgestubs/src/main/cc'
proof = json.loads((w / 'trace-driver.json').read_text())
assert proof['passed']
expected = proof['expectedConstructor']
template = r'''#include <cstddef>
#include <cstdint>
#include <iostream>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string_view>
#include "core/config.h"
#include "core/simif.h"
#include "bridges/tracerv.h"
static std::string hex(const char *text){std::ostringstream out;for(auto p=text;*p;++p)out<<std::hex<<std::setfill('0')<<std::setw(2)<<unsigned(static_cast<unsigned char>(*p));return out.str();}
// Actual runtime declarations with recording-only implementations. This does
// not initialize a runtime FPGA transport or decode a trace packet.
widget_t::widget_t(simif_t &s,const void *k):simif(s),kind(k){}
widget_t::~widget_t()=default;
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){throw std::logic_error("unused");}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){throw std::logic_error("unused");}
std::string_view simif_t::get_target_name()const{return config.target_name;}
int simif_t::run(simulation_t &){return 0;}
char tracerv_t::KIND;
tracerv_t::tracerv_t(simif_t &sim,StreamEngine &stream,const TRACERVBRIDGEMODULE_struct &mmio,int index,const std::vector<std::string> &args,int sidx,int depth,unsigned int ipc,const ClockInfo &clock)
 :streaming_bridge_driver_t(sim,stream,&KIND),mmio_addrs(mmio),stream_idx(sidx),stream_depth(depth),max_core_ipc(ipc),clock_info(clock){
 std::cout<<"{\"index\":"<<index<<",\"stream\":"<<sidx<<",\"depth\":"<<depth<<",\"ipc\":"<<ipc<<",\"clock_hex\":\""<<hex(clock.domain_name)<<"\",\"multiplier\":"<<clock.multiplier<<",\"divisor\":"<<clock.divisor<<",\"mmio\":[";
 const uint64_t addresses[]{mmio.initDone,mmio.traceEnable,mmio.hostTriggerPCStartHigh,mmio.hostTriggerPCStartLow,mmio.hostTriggerPCEndHigh,mmio.hostTriggerPCEndLow,mmio.hostTriggerCycleCountStartHigh,mmio.hostTriggerCycleCountStartLow,mmio.hostTriggerCycleCountEndHigh,mmio.hostTriggerCycleCountEndLow,mmio.hostTriggerStartInst,mmio.hostTriggerStartInstMask,mmio.hostTriggerEndInst,mmio.hostTriggerEndInstMask,mmio.triggerSelector};
 for(unsigned i=0;i<15;++i){if(i)std::cout<<',';std::cout<<addresses[i];}std::cout<<"]}\n";
}
tracerv_t::~tracerv_t()=default;
void tracerv_t::init(){}
void tracerv_t::tick(){}
void tracerv_t::flush(){}
struct MockSim final:simif_t{explicit MockSim(const TargetConfig &c):simif_t(c){}void write(size_t,uint32_t)override{}uint32_t read(size_t)override{return 0;}};
struct Registry{StreamEngine stream;StreamEngine *get_stream_engine(){return &stream;}void add_widget(tracerv_t *p){delete p;}};
int main(){TargetConfig config{{12,25,32},{4,22,512},1,std::nullopt,AXI4Config{4,22,512},{0,0},"tracerv-driver-proof"};MockSim simif(config);Registry registry;std::vector<std::string> args;
#define GET_SUBSTRUCT_CHECKS
#define GET_BRIDGE_CONSTRUCTOR
#include "ALLOCATED"
}
'''
source = w / 'constructor.cpp'
source.write_text(template.replace('ALLOCATED', str(w / 'trace-driver.const.h')))
binary = w / 'constructor'
command = ['/usr/bin/c++', '-std=c++17', '-I'+str(runtime), '-I'+str(bridges),
           '-I'+str(r / '.conda-env/include'), str(source), '-o', str(binary)]
with (w / 'constructor-build.log').open('w') as log:
    p = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
assert p.returncode == 0, (w / 'constructor-build.log').read_text()[-3000:]
p = subprocess.run([str(binary)], capture_output=True, text=True)
assert p.returncode == 0, p.stderr
(w / 'constructor-record.json').write_text(p.stdout)
actual = json.loads(p.stdout)
actual['clock'] = bytes.fromhex(actual.pop('clock_hex')).decode()
assert actual == expected, (actual, expected)
original_path = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else r / '.local/config-matrix/fpga-managed-control/allocation-cases/production-rocket-print/result.json'
original = json.loads(original_path.read_text())
region = next(row for row in original['regions'] if row['name'] == 'TracerVBridgeModule_0')
assert actual['mmio'] == [region['start'] + 4*i for i in range(15)]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
result = dict(passed=True, scope='Actual tracerv_t/struct declaration ABI with recording-only definitions. Constructor data agrees with retained trace metadata and original Scala global allocation. Runtime decoding/MMIO behavior is outside this harness.',
              constructor=actual, command=command, binary_sha256=sha(binary),
              evidence_sha256={str(p):sha(p) for p in [source, w/'trace-driver.json', w/'trace-driver.const.h', w/'constructor-record.json', original_path, Path(__file__)]},
              runtime_header_sha256={str(p):sha(p) for p in [bridges/'bridges/tracerv.h', runtime/'core/bridge_driver.h', runtime/'core/clock_info.h', runtime/'core/widget.h', runtime/'core/simif.h', runtime/'core/config.h']},
              completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w / 'constructor-verification.json').write_text(json.dumps(result, indent=2)+'\n')
print(f"Actual TracerV runtime constructor matches widget{actual['index']}, stream{actual['stream']}, 15 global addresses, retirement width and complete clock metadata", flush=True)
