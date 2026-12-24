#include "VNoCEvalNativeTop.h"
#include "source_noceval.h"
#include "noceval_endpoints.h"
#include "core/simulation.h"
#include "core/systematic_scheduler.h"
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

static uint64_t egressCallbacks=0,totalEgressCallbacks=0,firstSourceSuccessCycle=0;
extern "C" void __real_egress_tick(long long,const char*,long long,unsigned char*,unsigned char,unsigned char,unsigned char,long long,long long,unsigned char*,unsigned char*);
extern "C" void __wrap_egress_tick(long long id,const char *config,long long cycle,unsigned char *ready,unsigned char valid,unsigned char head,unsigned char tail,long long ingress,long long unique,unsigned char *success,unsigned char *fatal){
 require(id>=0&&id<2,"NoCEval01 egress id changed");++totalEgressCallbacks;if(id==0)++egressCallbacks;
 __real_egress_tick(id,config,cycle,ready,valid,head,tail,ingress,unique,success,fatal);
 if(*success&&!firstSourceSuccessCycle)firstSourceSuccessCycle=cycle+1;
}
static void build_widgets(simif_t &simif,widget_registry_t &registry,const std::vector<std::string> &args){
#define GET_CORE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
class stop_bridge : public bridge_driver_t {
 host &io;peek_poke_t &peek;bool stopped=false;
public:
 static char KIND;
 stop_bridge(host &io,peek_poke_t &peek):bridge_driver_t(io,&KIND),io(io),peek(peek){}
 void tick() override {if(io.edges==14&&peek.is_done()&&peek.is_precise_peekable())stopped=true;}
 bool terminate() override{return stopped;}
 int exit_code() override{return 37;}
};
char stop_bridge::KIND;
std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
int main(int argc,char **argv){try{
 bool zero=false,stop=false,profile=false,shortRun=false,flow=false;
 for(int i=1;i<argc;++i){std::string a=argv[i];zero|=a=="+max-cycles=0";stop|=a=="+test-stop";profile|=a=="+test-profile";shortRun|=a=="+max-cycles=100";flow|=a=="+test-flow";}
 host io(argc,argv);std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;build_widgets(io,registry,args);auto &peek=registry.get_widget<peek_poke_t>();
 if(stop)registry.add_widget(new stop_bridge(io,peek));
 auto simulation=create_simulation(io,registry,args);auto *scheduler=dynamic_cast<systematic_scheduler_t *>(simulation.get());require(scheduler,"production scheduler missing");unsigned profileChecks=0;
 if(profile)scheduler->register_task(14,[&](){require(io.edges==14&&egressCallbacks==6,"profile observed uncommitted NoC source callbacks");++profileChecks;return uint64_t(100000);});
 int result=0;
 if(flow)result=io.run(*simulation);
 else{auto &master=registry.get_widget<master_t>();for(unsigned n=0;!master.is_init_done();++n)require(n<2000,"native master init timeout");require(!master.check_fingerprint(),"native fingerprint");simulation->simulation_init();result=simulation->simulation_run();simulation->simulation_finish();}
 const auto edges=io.edges,steps=uint64_t(io.stepWrites),pokes=uint64_t(io.pokeWrites),calls=egressCallbacks;io.idle(100);require(io.edges==edges&&io.stepWrites==steps&&io.pokeWrites==pokes&&egressCallbacks==calls,"production final paused horizon added edge/poke/callback");
 const uint64_t expected=zero?0:stop?14:shortRun?100:reference_reset_cycles+reference_original_first_success;
 std::fprintf(stderr,"PRODUCTION_TIMELINE edges=%llu steps=%u callbacks=%llu expected=%llu reset=%llu firstNative=%llu firstSource=%llu logical=%llu\n",(unsigned long long)io.edges,io.stepWrites,(unsigned long long)egressCallbacks,(unsigned long long)expected,(unsigned long long)io.resetEdges,(unsigned long long)io.firstSuccessEdge,(unsigned long long)firstSourceSuccessCycle,(unsigned long long)io.logical());require(io.edges==expected&&io.stepWrites==expected&&egressCallbacks==(expected?expected-reference_reset_cycles:0),"production NoC01 target credit/source callback mismatch");require(totalEgressCallbacks==2*egressCallbacks,"NoCEval01 skipped or repeated an original egress endpoint");require(profileChecks==(profile?1u:0u),"production profiling task count");
 require(result==(stop?37:zero&&flow?1:0),"production NoC exit code mismatch");
 if(zero)require(io.pokeWrites==0&&egressCallbacks==0,"zero horizon published source input or callback");
 if(!zero&&!stop&&!shortRun){require(io.success()&&registry.get_widget<groundtest_t>().terminate()&&!simulation->simulation_timed_out(),"production GroundTest did not terminate successfully");require(io.firstSuccessEdge==reference_reset_cycles+reference_original_first_success&&firstSourceSuccessCycle==reference_original_first_success&&io.logical()==reference_original_first_success,"production original NoC success timeline changed");}
 std::printf("{\"target_edges\":%llu,\"reset_edges\":%llu,\"source_egress_callbacks\":%llu,\"first_original_success_edge\":%llu,\"first_source_success_cycle\":%llu,\"step_writes\":%u,\"profile_checks\":%u,\"zero_no_poke_or_callback\":%s,\"final_horizon_no_edge_or_callback\":true,\"exit_code\":%d}\n",(unsigned long long)io.edges,(unsigned long long)io.resetEdges,(unsigned long long)egressCallbacks,(unsigned long long)io.firstSuccessEdge,(unsigned long long)firstSourceSuccessCycle,io.stepWrites,profileChecks,zero?"true":"false",result);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"NoCEval production runtime: %s\n",e.what());return 1;}}
