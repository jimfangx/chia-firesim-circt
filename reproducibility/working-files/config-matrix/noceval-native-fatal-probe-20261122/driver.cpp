#include "VNoCEvalNativeTop.h"
#include "source_noceval.h"
#include "noceval_endpoints.h"
#include "core/simulation.h"
#include "core/systematic_scheduler.h"
#include "trace_reference.h"
#include "trace_native_fatal.h"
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
 bool fatal(){return trace_native_fatal(*dut);}
};


uint64_t source_audit_events();bool source_audit_complete();
static void build_widgets(simif_t &simif,widget_registry_t &registry,const std::vector<std::string> &args){
#define GET_CORE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
int main(int argc,char **argv){try{
 bool zero=false;for(int i=1;i<argc;++i)zero|=std::string(argv[i])=="+max-cycles=0";
 host io(argc,argv);std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;build_widgets(io,registry,args);auto simulation=create_simulation(io,registry,args);auto &master=registry.get_widget<master_t>();for(unsigned n=0;!master.is_init_done();++n)require(n<2000,"native master init");require(!master.check_fingerprint(),"native fingerprint");simulation->simulation_init();int result=simulation->simulation_run();simulation->simulation_finish();
 auto edges=io.edges,calls=source_audit_events();unsigned writes=io.writes,steps=io.stepWrites,pokes=io.pokeWrites;io.idle(100);require(io.edges==edges&&source_audit_events()==calls&&io.writes==writes&&io.stepWrites==steps&&io.pokeWrites==pokes,"final horizon advanced native target or original callback");
 if(zero)require(io.edges==0&&source_audit_events()==0&&io.stepWrites==0&&io.pokeWrites==0&&!io.fatal(),"zero horizon ran original source callback or target edge");
 else{require(source_audit_complete()&&calls==reference_original_events,"native source omitted original callback events");require(io.edges==8+reference_original_frames&&io.resetEdges==8&&io.logical()==reference_original_frames&&io.stepWrites==io.edges,"native original completion timeline differs");if(reference_original_failed)require(result==1&&!simulation->simulation_timed_out()&&!io.success()&&!registry.get_widget<groundtest_t>().terminate()&&io.fatal(),"native original source failure was not retired");else require(result==0&&!simulation->simulation_timed_out()&&io.success()&&registry.get_widget<groundtest_t>().terminate()&&io.firstSuccessEdge==io.edges&&!io.fatal(),"native original NoC did not terminate successfully");}
 std::printf("{\"actual_target_edges\":%llu,\"first_original_success_edge\":%llu,\"reset_edges\":%llu,\"source_callback_events\":%llu,\"original_counter\":%llu,\"step_writes\":%u,\"zero_no_callback_or_edge\":%s,\"final_horizon_no_callback_or_edge\":true,\"exit_code\":%d,\"native_fatal_register\":%s}\n",(unsigned long long)io.edges,(unsigned long long)io.firstSuccessEdge,(unsigned long long)io.resetEdges,(unsigned long long)calls,(unsigned long long)io.logical(),io.stepWrites,zero?"true":"false",result,io.fatal()?"true":"false");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"Native NoCEval original full-network comparison: %s\n",e.what());return 1;}}
