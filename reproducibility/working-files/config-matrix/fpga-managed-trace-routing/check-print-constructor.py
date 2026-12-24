from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-trace-routing';proof=json.loads((w/'print-driver.json').read_text());assert proof['passed'];expected=proof['expectedConstructor'];headers=r/'sims/firesim/sim/midas/src/main/cc'
template=r'''#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string_view>
#include "core/config.h"
#include "bridges/synthesized_prints.h"
#include "DECODER"
static std::string hex(const char *text){std::ostringstream out;for(auto p=text;*p;++p)out<<std::hex<<std::setfill('0')<<std::setw(2)<<unsigned(static_cast<unsigned char>(*p));return out.str();}
// Use the actual runtime declarations and ABI. These definitions record
// constructor arguments and deliberately implement no MMIO/stream activity.
widget_t::widget_t(simif_t &s,const void *k):simif(s),kind(k){}
widget_t::~widget_t()=default;
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){throw std::logic_error("unused");}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){throw std::logic_error("unused");}
std::string_view simif_t::get_target_name()const{return config.target_name;}
int simif_t::run(simulation_t &){return 0;}
char synthesized_prints_t::KIND;
synthesized_prints_t::synthesized_prints_t(simif_t &sim,StreamEngine &stream,const PRINTBRIDGEMODULE_struct &mmio,unsigned index,const std::vector<std::string> &args,const std::vector<Print> &records,unsigned bytes,unsigned mask,unsigned sidx,unsigned depth,const ClockInfo &clock)
 :streaming_bridge_driver_t(sim,stream,&KIND),mmio_addrs(mmio),prints(records),token_bytes(bytes),idle_cycles_mask(mask),stream_idx(sidx),stream_depth(depth),clock_info(clock),printno(index){
 std::cout<<"{\"index\":"<<index<<",\"stream\":"<<sidx<<",\"depth\":"<<depth<<",\"bytes\":"<<bytes<<",\"mask\":"<<mask<<",\"clock_hex\":\""<<hex(clock.domain_name)<<"\",\"multiplier\":"<<clock.multiplier<<",\"divisor\":"<<clock.divisor<<",\"mmio\":["<<mmio.startCycleL<<','<<mmio.startCycleH<<','<<mmio.endCycleL<<','<<mmio.endCycleH<<','<<mmio.doneInit<<','<<mmio.flushNarrowPacket<<"],\"prints\":[";
 for(size_t i=0;i<records.size();++i){auto &p=records[i];if(i)std::cout<<',';std::cout<<"{\"offset\":"<<p.print_offset<<",\"format_hex\":\""<<hex(p.format_string)<<"\",\"widths\":[";for(size_t j=0;j<p.argument_widths.size();++j){if(j)std::cout<<',';std::cout<<p.argument_widths[j];}std::cout<<"]}";}std::cout<<"]}\n";
}
synthesized_prints_t::~synthesized_prints_t()=default;
void synthesized_prints_t::init(){}
void synthesized_prints_t::tick(){}
void synthesized_prints_t::flush(){}
struct MockSim final:simif_t{explicit MockSim(const TargetConfig &c):simif_t(c){}void write(size_t,uint32_t)override{}uint32_t read(size_t)override{return 0;}};
struct Registry{StreamEngine stream;StreamEngine *get_stream_engine(){return &stream;}void add_widget(synthesized_prints_t *p){delete p;}};
int main(){TargetConfig config{{1,12,32},{4,22,512},1,std::nullopt,AXI4Config{4,22,512},{0,0},"print-driver-proof"};MockSim simif(config);Registry registry;std::vector<std::string> args;
#define GET_SUBSTRUCT_CHECKS
#define GET_BRIDGE_CONSTRUCTOR
#include "ALLOCATED"
}
'''
source=w/'print-constructor.cpp';source.write_text(template.replace('DECODER',str(w/'print-driver.decoders.h')).replace('ALLOCATED',str(w/'print-driver.const.h')));binary=w/'print-constructor';cmd=['/usr/bin/c++','-std=c++17','-I'+str(headers),'-I'+str(r/'.conda-env/include'),str(source),'-L'+str(r/'.conda-env/lib'),'-Wl,-rpath,'+str(r/'.conda-env/lib'),'-lgmp','-o',str(binary)]
with (w/'print-constructor-build.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'print-constructor-build.log').read_text()[-3000:]
p=subprocess.run([str(binary)],capture_output=True,text=True);assert p.returncode==0,p.stderr;(w/'print-constructor-record.json').write_text(p.stdout);actual=json.loads(p.stdout);actual['clock']=bytes.fromhex(actual.pop('clock_hex')).decode();
for row in actual['prints']:row['format']=bytes.fromhex(row.pop('format_hex')).decode()
assert actual==expected,(actual,expected)
original=json.loads((r/'.local/config-matrix/fpga-managed-control/allocation-cases/production-rocket-print/result.json').read_text());region=next(x for x in original['regions'] if x['name']=='PrintBridgeModule_0');assert actual['mmio']==[region['start']+4*i for i in range(6)]
result=dict(passed=True,scope='Generated raw Print decoder and allocated constructor compile against actual runtime class/struct declarations, execute with recording-only method definitions, and agree with retained source constructor/layout and original Scala global allocation. Runtime decoding/MMIO behavior is outside this recording harness.',command=cmd,constructor=actual,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),runtime_header_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [headers/'bridges/synthesized_prints.h',headers/'core/bridge_driver.h',headers/'core/clock_info.h',headers/'core/widget.h',headers/'core/simif.h',headers/'core/config.h']},evidence_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [w/'print-driver.json',w/'print-driver.const.h',w/'print-driver.decoders.h',w/'print-constructor-record.json',Path(__file__)]},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'print-constructor-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('actual Print runtime ABI constructor matches: widget0, engine stream1, six global MMIO addresses and complete print/clock metadata',flush=True)
