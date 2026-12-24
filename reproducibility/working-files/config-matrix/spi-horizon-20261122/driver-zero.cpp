#include <algorithm>
#include "bridges/clock.h"
#include "core/widget_registry.h"
#include "core/systematic_scheduler.h"
#include "core/simulation.h"
#include "core/bridge_driver.h"
#include "VTransportTop.h"
#include "spi_flash_host_runtime.h"
#include "spi_flash_endpoints.h"
#include "core/config.h"
#include "source_flash.h"
#include <cstdio>
#include <fstream>
#include <limits>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

struct frame {unsigned p,q;};
static void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
// Only the platform endpoint is replaced by the actual Verilated native AXI
// bus. The production PeekPoke driver and widget methods execute unchanged.
// Actual simif and simulation implementations are linked below.
static TargetConfig fixture_config{};
class host : public simif_t {
 std::unique_ptr<VerilatedContext> context;
 std::unique_ptr<VTransportTop> dut;
 uint32_t seed=0x9b715d23;
 bool nextPending=false,nextAccepted=false;
 uint64_t nextRelease=0,captureRelease=std::numeric_limits<uint64_t>::max();
 unsigned heldNext=6,goldenQ=0,expectedCaptured=0;
 bool sourceReset=true,framePrepared=false;
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t lastEdgeCycle=0,cycles=0,edges=0,captureChecks=0,awStalls=0,wStalls=0,rStalls=0,bStalls=0;
 unsigned writes=0,reads=0,requestReads=0;
 host(int argc,char **argv):simif_t(fixture_config),context(std::make_unique<VerilatedContext>()){
  context->threads(1);context->commandArgs(argc,argv);dut=std::make_unique<VTransportTop>(context.get());
  dut->clock=0;dut->hostReset=1;dut->next_p_valid=0;dut->next_p_bits=6;dut->captured_ready=0;
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;dut->ctrl_b_ready=0;dut->ctrl_ar_valid=0;dut->ctrl_r_ready=0;
  dut->ctrl_aw_bits_len=0;dut->ctrl_aw_bits_size=2;dut->ctrl_aw_bits_burst=1;
  dut->ctrl_aw_bits_lock=0;dut->ctrl_aw_bits_cache=0;dut->ctrl_aw_bits_prot=0;dut->ctrl_aw_bits_qos=0;dut->ctrl_aw_bits_region=0;dut->ctrl_aw_bits_user=0;
  dut->ctrl_w_bits_strb=15;dut->ctrl_w_bits_last=1;dut->ctrl_w_bits_user=0;
  dut->ctrl_ar_bits_len=0;dut->ctrl_ar_bits_size=2;dut->ctrl_ar_bits_burst=1;
  dut->ctrl_ar_bits_lock=0;dut->ctrl_ar_bits_cache=0;dut->ctrl_ar_bits_prot=0;dut->ctrl_ar_bits_qos=0;dut->ctrl_ar_bits_region=0;dut->ctrl_ar_bits_user=0;
  for(unsigned i=0;i<6;i++)pulse();dut->hostReset=0;for(unsigned i=0;i<6;i++)pulse();
 }
 ~host(){
  std::fprintf(stderr,"native host teardown begin\n");
  Verilated::threadContextp(context.get());dut->final();dut.reset();
  Verilated::threadContextp(nullptr);context.reset();
  std::fprintf(stderr,"native host teardown finished\n");
 }
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 events pulse(){
  if(cycles>1000000)throw std::runtime_error("horizon fixture exceeded deterministic host-cycle progress bound");
  if(injectEarlyStep && cycles>lastEdgeCycle+4000)throw std::runtime_error("injected early STEP deadlocks native target");
  Verilated::threadContextp(context.get());dut->clock=0;dut->next_p_valid=nextPending&&cycles>=nextRelease;dut->next_p_bits=heldNext;
  dut->captured_ready=cycles>=captureRelease&&(rnd()%4!=0);dut->eval();
  bool next=dut->next_p_valid&&dut->next_p_ready;
  if(!dut->hostReset&&dut->captured_valid&&dut->captured_ready){require(dut->captured_bits==expectedCaptured,"captured flash response belongs to wrong target cycle");++captureChecks;}
  events e{bool(dut->ctrl_aw_valid&&dut->ctrl_aw_ready),bool(dut->ctrl_w_valid&&dut->ctrl_w_ready),bool(dut->ctrl_b_ready&&dut->ctrl_b_valid),bool(dut->ctrl_ar_valid&&dut->ctrl_ar_ready),bool(dut->ctrl_r_valid&&dut->ctrl_r_ready),dut->ctrl_b_bits_resp,dut->ctrl_r_bits_resp,dut->ctrl_r_bits_data};
  awStalls+=dut->ctrl_aw_valid&&!dut->ctrl_aw_ready;wStalls+=dut->ctrl_w_valid&&!dut->ctrl_w_ready;rStalls+=dut->ctrl_r_valid&&!dut->ctrl_r_ready;bStalls+=dut->ctrl_b_valid&&!dut->ctrl_b_ready;
  dut->clock=1;dut->eval();
  if(next){nextPending=false;nextAccepted=true;}
  if(!dut->hostReset&&dut->actualClock){
   require(framePrepared&&nextAccepted,"unexpected extra target edge or missing command token");
   ++edges;lastEdgeCycle=cycles;expectedCaptured=sourceReset?0:goldenQ;framePrepared=false;nextAccepted=false;captureRelease=std::numeric_limits<uint64_t>::max();
  }
  dut->clock=0;dut->eval();context->timeInc(1);++cycles;if(cycles%20000==0)std::fprintf(stderr,"progress host=%llu edges=%llu logical=%llu\n",(unsigned long long)cycles,(unsigned long long)edges,(unsigned long long)logical());return e;
 }
 void arm(unsigned next,unsigned q,bool reset){
  require(!framePrepared&&!nextPending&&!nextAccepted,"next frame prepared before previous target edge");
  heldNext=next;goldenQ=q;sourceReset=reset;framePrepared=true;nextPending=true;nextRelease=cycles+rnd()%7;
 }
 void release(){captureRelease=cycles+4+rnd()%17;}
 void write_word(unsigned word,unsigned value){
  dut->ctrl_aw_bits_addr=word*4;dut->ctrl_aw_bits_id=writes&4095;dut->ctrl_w_bits_id=writes&4095;dut->ctrl_w_bits_data=value;
  unsigned awDelay=rnd()%4,wDelay=rnd()%4;bool aw=false,w=false;unsigned count=0;
  dut->ctrl_b_ready=0;
  while(!aw||!w){
   dut->ctrl_aw_valid=!aw&&count>=awDelay;dut->ctrl_w_valid=!w&&count>=wDelay;
   auto e=pulse();aw|=e.aw;w|=e.w;require(++count<2000,"AXI write timeout");
  }
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;
  while(true){dut->ctrl_b_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI B timeout");if(e.b){require(e.bresp==0,"bad AXI write response");break;}}
  dut->ctrl_b_ready=0;++writes;
 }
 unsigned read_word(unsigned word){
  dut->ctrl_ar_bits_addr=word*4;dut->ctrl_ar_bits_id=reads&4095;dut->ctrl_ar_valid=1;dut->ctrl_r_ready=0;
  unsigned count=0;
  while(true){auto e=pulse();require(++count<2000,"AXI AR timeout");if(e.ar)break;}
  dut->ctrl_ar_valid=0;unsigned data=0;
  while(true){dut->ctrl_r_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI R timeout");if(e.r){require(e.rresp==0,"bad AXI read response");data=e.rdata;break;}}
  dut->ctrl_r_ready=0;++reads;return data;
 }
 void wait(unsigned word){for(unsigned i=0;i<2000;i++)if(read_word(word))return;throw std::runtime_error("PeekPoke synchronization timeout");}
 void idle(unsigned n){while(n--)pulse();}
 bool injectEarlyStep=false,injectResponseDelay=false,factoryTestActive=false;
 const std::vector<frame> *trace=nullptr;size_t traceIndex=0;unsigned previousResponse=0;
 uint64_t hostLatch=0,targetLatch=0,lastReleasedEdge=0;
 void service_capture(){if(lastReleasedEdge!=edges){release();lastReleasedEdge=edges;}}
 void write(size_t address,uint32_t value) override {
  if(address>=4096){if(address==4104)hostLatch=cycles;else if(address==4116)targetLatch=logical()-1;else throw std::runtime_error("unknown monitor write");return;}
  if(injectEarlyStep && address==24){write_word(3,1);release();}
  if(injectResponseDelay&&address==24){auto original=value;value=previousResponse;previousResponse=original;}
  write_word(address/4,value);
 }
 uint32_t read(size_t address) override {
  if(address>=4096){switch(address){case 4096:return uint32_t(hostLatch);case 4100:return uint32_t(hostLatch>>32);case 4108:return uint32_t(targetLatch);case 4112:return uint32_t(targetLatch>>32);default:throw std::runtime_error("unknown monitor read");}}
  auto data=read_word(address/4);
  if(address==28)++requestReads;
  if(factoryTestActive&&address==28){
   require(trace&&traceIndex<trace->size()&&data==(*trace)[traceIndex].p,"factory received wrong current-cycle pin request");
   auto next=(*trace)[traceIndex+1<trace->size()?traceIndex+1:traceIndex].p;
   arm(next,(*trace)[traceIndex].q,false);++traceIndex;
  }
  return data;
 }
 uint64_t logical(){return dut->observe_tCycle;}
};


std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
class test_consumer : public bridge_driver_t {
 host &io;size_t horizon;bool stop,abortPending;bool stopped=false;
public:
 uint64_t readsAtStop=0,writesAtStop=0,edgesAtStop=0;
 static char KIND;
 test_consumer(host &io,size_t horizon,bool stop,bool abortPending):bridge_driver_t(io,&KIND),io(io),horizon(horizon),stop(stop),abortPending(abortPending){}
 void tick() override {
  require(!stopped,"terminated bridge was serviced again");
  io.service_capture();
  if(stop&&!abortPending&&io.edges>=horizon+1){io.wait(4);io.wait(8);stopped=true;}
  // Terminate with the final response published but the deliberately held
  // capture backpressure still blocking this target edge. Never force it out.
  if(abortPending&&io.traceIndex>=horizon&&io.edges==horizon){stopped=true;}
  if(stopped){readsAtStop=io.reads;writesAtStop=io.writes;edgesAtStop=io.edges;}
 }
 bool terminate() override{return stopped;}
 int exit_code() override{return 37;}
};
char test_consumer::KIND;
static unsigned image_byte(const std::string &image,unsigned address){std::ifstream f(image,std::ios::binary);f.seekg(address);return uint8_t(f.get());}
int main(int argc,char **argv){
 try{
  std::string path,image;size_t horizon=2315;bool profile=false,stop=false,abortPending=false;
  for(int i=1;i<argc;++i){std::string a=argv[i];if(a.find("+pins=")==0)path=a.substr(6);if(a.find("+spiflash0=")==0)image=a.substr(11);profile|=a=="+test-profile";stop|=a=="+test-stop";abortPending|=a=="+test-abort";}
  std::ifstream file(path);std::vector<frame> frames;frame f;while(file>>f.p>>f.q)frames.push_back(f);require(frames.size()==6601,"source trace incomplete");
  host io(argc,argv);
  io.arm(6,0,true);io.write_word(5,1);io.wait(8);io.write_word(6,0);io.write_word(3,1);io.release();io.wait(4);io.wait(8);
  require(io.read_word(7)==6&&io.edges==1&&io.logical()==1,"fixture bootstrap");
  std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;
  auto configs=spi_flash_host_configs();
  registry.add_widget(new peek_poke_t(io,PEEKPOKEBRIDGEMODULE_struct{12,16,32},0,args,
    peek_poke_t::PortMap{{"reset",{20,1}},{configs[0].response,{24,1}}},
    peek_poke_t::PortMap{{configs[0].request,{28,1}}}));
  // This clock widget reads only observed native counters. It cannot drive
  // FAME, flash or PeekPoke and cannot affect the pass/fail target-edge count.
  registry.add_widget(new clockmodule_t(io,CLOCKBRIDGEMODULE_struct{4096,4100,4104,4108,4112,4116},0,args));
  auto *consumer=new test_consumer(io,horizon,stop,abortPending);
  registry.add_widget(consumer);
  auto simulation=create_simulation(io,registry,args);
  auto *scheduler=dynamic_cast<systematic_scheduler_t *>(simulation.get());require(scheduler,"actual scheduler unavailable");
  unsigned profileChecks=0;
  if(profile)scheduler->register_task(horizon,[&](){
    require(io.edges==horizon+1&&io.logical()==horizon+1,"profile task ran at wrong target horizon");
    require(image_byte(image,1048572)==169,"profile saw uncommitted final source write");
    ++profileChecks;return uint64_t(10000);
  });
  io.trace=&frames;io.factoryTestActive=true;
  int result=simulation->simulation_run();io.factoryTestActive=false;
  const auto edges=io.edges,logical=io.logical();const auto writes=io.writes;
  io.idle(100);require(io.edges==edges&&io.logical()==logical&&io.writes==writes,"driver flushed with another target edge or MMIO write");
  if(stop||abortPending)require(io.writes==consumer->writesAtStop,"termination published another response or STEP");
  if(abortPending){require(result==37&&edges<=horizon+1,"inflight abort did not stop promptly");require(io.reads-consumer->readsAtStop<=2,"abort waited for pending STEP instead of nonblocking query");}
  else if(std::find(args.begin(),args.end(),"+max-cycles=0")!=args.end()){require(result==0&&edges==1&&logical==1,"zero-cycle scheduler advanced target");require(image_byte(image,1048572)==231,"zero-cycle scheduler changed image");}
  else {require(image_byte(image,1048572)==169,"driver omitted final paused source write");require(result==(stop?37:0),"driver lost termination exit code");require(io.edges==horizon+1+(profile?1:0),"driver stepped beyond horizon");}
  require(profileChecks==(profile?1:0),"profile task not executed exactly once");
  std::printf("{\"driver_result\":%d,\"actual_target_edges\":%llu,\"logical_cycles\":%llu,\"profile_checks\":%u,\"abort_pending\":%s,\"image_byte\":%u,\"no_flush_edge_or_write\":true}\n",result,(unsigned long long)edges,(unsigned long long)logical,profileChecks,abortPending?"true":"false",image_byte(image,1048572));
  if(stop||abortPending)std::printf("{\"termination_target_edges\":%llu,\"post_termination_reads\":%llu,\"post_termination_writes\":%llu}\n",(unsigned long long)consumer->edgesAtStop,(unsigned long long)(io.reads-consumer->readsAtStop),(unsigned long long)(io.writes-consumer->writesAtStop));
  return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI actual run loop: %s\n",e.what());return 1;}
}
