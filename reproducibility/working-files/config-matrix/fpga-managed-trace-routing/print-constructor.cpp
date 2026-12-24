#include <cstddef>
#include <cstdint>
#include <iomanip>
#include <sstream>
#include <stdexcept>
#include <string_view>
#include "core/config.h"
#include "bridges/synthesized_prints.h"
#include "/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-trace-routing/print-driver.decoders.h"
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
#include "/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-trace-routing/print-driver.const.h"
}
