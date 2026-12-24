#include "VNoCEvalNativeTop.h"
#include "source_noceval.h"
#include "noceval_endpoints.h"
#include "groundtest-binding.h"
#include "reference-timeline.h"
#include "core/config.h"
#include "core/widget_registry.h"
#include "core/bridge_driver.h"
#include "bridges/groundtest.h"
#define GET_INCLUDES
#include "FireSim-generated.const.h"
#undef GET_INCLUDES
#define GET_METASIM_INTERFACE_CONFIG
#include "FireSim-generated.const.h"
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>
static void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}
int simif_t::run(simulation_t &){std::abort();}
class host : public simif_t {
 std::unique_ptr<VerilatedContext> context;
 std::unique_ptr<VNoCEvalNativeTop> dut;
 uint32_t seed=0x9b715d23;
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t cycles=0,edges=0,resetEdges=0,rStalls=0,bStalls=0,firstSuccessEdge=0;
 unsigned writes=0,reads=0,stepWrites=0,pokeWrites=0;
 host(int argc,char **argv):simif_t(conf_target){auto *previous=Verilated::threadContextp();context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);dut=std::make_unique<VNoCEvalNativeTop>(context.get());dut->clock=0;dut->reset=1;
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;dut->ctrl_b_ready=0;dut->ctrl_ar_valid=0;dut->ctrl_r_ready=0;
  dut->ctrl_aw_bits_len=0;dut->ctrl_aw_bits_size=2;dut->ctrl_aw_bits_burst=1;dut->ctrl_aw_bits_lock=0;dut->ctrl_aw_bits_cache=0;dut->ctrl_aw_bits_prot=0;dut->ctrl_aw_bits_qos=0;dut->ctrl_aw_bits_region=0;dut->ctrl_aw_bits_user=0;dut->ctrl_w_bits_strb=15;dut->ctrl_w_bits_last=1;dut->ctrl_w_bits_user=0;
  dut->ctrl_ar_bits_len=0;dut->ctrl_ar_bits_size=2;dut->ctrl_ar_bits_burst=1;dut->ctrl_ar_bits_lock=0;dut->ctrl_ar_bits_cache=0;dut->ctrl_ar_bits_prot=0;dut->ctrl_ar_bits_qos=0;dut->ctrl_ar_bits_region=0;dut->ctrl_ar_bits_user=0;
  for(unsigned i=0;i<6;i++)pulse();dut->reset=0;for(unsigned i=0;i<6;i++)pulse();Verilated::threadContextp(previous);
 }
 ~host(){auto *previous=Verilated::threadContextp();Verilated::threadContextp(context.get());dut->final();dut.reset();context.reset();Verilated::threadContextp(previous);}
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 events pulse(){auto *previous=Verilated::threadContextp();Verilated::threadContextp(context.get());require(cycles<100000000,"native NoCEval exceeded host-cycle progress bound");dut->clock=0;dut->eval();uint64_t before=dut->observe_cycle;bool targetReset=dut->observe_reset;
  events e{bool(dut->ctrl_aw_valid&&dut->ctrl_aw_ready),bool(dut->ctrl_w_valid&&dut->ctrl_w_ready),bool(dut->ctrl_b_ready&&dut->ctrl_b_valid),bool(dut->ctrl_ar_valid&&dut->ctrl_ar_ready),bool(dut->ctrl_r_valid&&dut->ctrl_r_ready),dut->ctrl_b_bits_resp,dut->ctrl_r_bits_resp,dut->ctrl_r_bits_data};rStalls+=dut->ctrl_r_valid&&!dut->ctrl_r_ready;bStalls+=dut->ctrl_b_valid&&!dut->ctrl_b_ready;
  dut->clock=1;dut->eval();if(!dut->reset&&dut->observe_clock){++edges;resetEdges+=targetReset;require(dut->observe_cycle==(targetReset?0:before+1),"actual NoC counter/reset changed outside original edge semantics");}
  if(!firstSuccessEdge&&dut->observe_success)firstSuccessEdge=edges;dut->clock=0;dut->eval();context->timeInc(1);++cycles;Verilated::threadContextp(previous);return e;
 }
 void write(size_t address,uint32_t value) override {if(address==12){require(value==1,"NoCEval requires one-cycle source credit");++stepWrites;}if(address>=20&&address<48)++pokeWrites;
  dut->ctrl_aw_bits_addr=address;dut->ctrl_aw_bits_id=writes&4095;dut->ctrl_w_bits_id=writes&4095;dut->ctrl_w_bits_data=value;unsigned awDelay=rnd()%4,wDelay=rnd()%4;bool aw=false,w=false;unsigned count=0;dut->ctrl_b_ready=0;
  while(!aw||!w){dut->ctrl_aw_valid=!aw&&count>=awDelay;dut->ctrl_w_valid=!w&&count>=wDelay;auto e=pulse();aw|=e.aw;w|=e.w;require(++count<2000,"AXI write timeout");}dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;
  while(true){dut->ctrl_b_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI B timeout");if(e.b){require(e.bresp==0,"bad AXI write response");break;}}dut->ctrl_b_ready=0;++writes;
 }
 uint32_t read(size_t address) override {dut->ctrl_ar_bits_addr=address;dut->ctrl_ar_bits_id=reads&4095;dut->ctrl_ar_valid=1;dut->ctrl_r_ready=0;unsigned count=0;
  while(true){auto e=pulse();require(++count<2000,"AXI AR timeout");if(e.ar)break;}dut->ctrl_ar_valid=0;unsigned data=0;
  while(true){dut->ctrl_r_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI R timeout");if(e.r){require(e.rresp==0,"bad AXI read response");data=e.rdata;break;}}dut->ctrl_r_ready=0;++reads;return data;
 }
 void idle(unsigned n){while(n--)pulse();}
 uint64_t logical(){return dut->observe_cycle;}
 bool success(){return dut->observe_success;}
};
class audited_backend : public noceval_backend {
 source_noceval source;noceval_requests previous;
public:
 unsigned calls=0,resetCalls=0,firstSuccessBatch=0;bool delay=false;
 audited_backend(int argc,char **argv):source(argc,argv){}
 noceval_requests evaluate(const noceval_requests &r) override {require(r.size()==2,"unexpected source endpoint count");require(bool(r[0][0]&1)==bool(r[1][0]&1),"original endpoints have different reset");++calls;resetCalls+=r[0][0]&1;auto output=source.evaluate(r);if((output[1][0]&2)&&!firstSuccessBatch)firstSuccessBatch=calls;if(delay){auto current=output;if(previous.empty()){previous=output;for(auto &v:previous)for(auto &w:v)w=0;}output=previous;previous=current;}return output;}
};
static void build_widgets(simif_t &simif,widget_registry_t &registry,const std::vector<std::string> &args){
#define GET_CORE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
 registry.add_widget(new groundtest_t(simif,args,GROUNDTESTBRIDGEMODULE_struct{source_groundtest_success_address}));
}
int main(int argc,char **argv){try{bool zero=false,delay=false;for(int i=1;i<argc;++i){std::string a=argv[i];zero|=a=="+zero";delay|=a=="+delay-response";}
 host io(argc,argv);std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;build_widgets(io,registry,args);auto &master=registry.get_widget<master_t>();for(unsigned n=0;!master.is_init_done();++n)require(n<2000,"native master initialization timeout");require(!master.check_fingerprint(),"native master fingerprint");for(auto *b:registry.get_all_bridges())b->init();auto &peek=registry.get_widget<peek_poke_t>();auto &ground=registry.get_widget<groundtest_t>();auto &clock=registry.get_widget<clockmodule_t>();audited_backend backend(argc,argv);backend.delay=delay;noceval_cycle_coordinator coor(peek,backend,noceval_host_endpoints());
 unsigned initialServices=0;require(coor.settle([&](){io.idle(2);return ++initialServices<2000;}),"native first precise snapshot without target step unavailable");require(io.edges==0&&backend.calls==0&&io.stepWrites==0&&io.pokeWrites==0,"native zero horizon issued target edge or source callback");auto resetWrites=io.writes;require(coor.settle([](){throw std::runtime_error("cached settle serviced bridges");return false;}),"cached settle");require(io.writes==resetWrites,"cached settle wrote MMIO");
 for(unsigned n=0;n<(zero?0u:125010u)&&!ground.terminate();++n){bool ok=coor.advance_one([&](){for(auto *b:registry.get_all_bridges())b->tick();return !ground.terminate();});if(!ok)break;if(n%10000==0)std::fprintf(stderr,"native NoC progress credit=%u physical=%llu logical=%llu\n",n+1,(unsigned long long)io.edges,(unsigned long long)io.logical());}
 require(coor.settle([](){return true;}),"native final paused settle");auto finalCycle=clock.tcycle();const uint64_t edges=io.edges,steps=io.stepWrites,pokes=io.pokeWrites,calls=backend.calls;io.idle(100);require(io.edges==edges&&io.stepWrites==steps&&io.pokeWrites==pokes&&backend.calls==calls,"final horizon granted target edge/poke/source callback");
 if(zero)require(io.edges==0&&backend.calls==0&&io.stepWrites==0&&io.pokeWrites==0,"zero-run changed original traffic state");else{require(ground.terminate()&&io.success(),"native original NoC did not satisfy original success criteria");require(io.edges==reference_reset_cycles+reference_monitor_first_success&&io.resetEdges==reference_reset_cycles&&io.logical()==reference_monitor_first_success&&io.firstSuccessEdge==reference_reset_cycles+reference_original_first_success&&backend.firstSuccessBatch==io.firstSuccessEdge,"native NoC original source timeline differs");require(backend.calls==io.edges&&backend.resetCalls==reference_reset_cycles&&coor.completed_cycles()==io.edges&&io.stepWrites==io.edges,"source callbacks and actual target edges differ");}
 std::printf("{\"first_original_success_edge\":%llu,\"first_source_success_batch\":%u,\"native_full_noc_success\":%s,\"actual_target_edges\":%llu,\"reset_edges\":%llu,\"original_noc_counter\":%llu,\"source_callback_batches\":%u,\"native_groundtest_success\":%s,\"clock_tokens_enqueued\":%llu,\"mmio_reads\":%u,\"mmio_writes\":%u,\"host_cycles\":%llu,\"r_stalls\":%llu,\"b_stalls\":%llu,\"zero_horizon_no_edge_or_callback\":true,\"final_horizon_no_extra_step_poke_or_callback\":true}\n",(unsigned long long)io.firstSuccessEdge,backend.firstSuccessBatch,zero?"false":"true",(unsigned long long)io.edges,(unsigned long long)io.resetEdges,(unsigned long long)io.logical(),backend.calls,ground.terminate()?"true":"false",(unsigned long long)finalCycle,io.reads,io.writes,(unsigned long long)io.cycles,(unsigned long long)io.rStalls,(unsigned long long)io.bStalls);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"NoCEval full native runtime: %s\n",e.what());return 1;}}
