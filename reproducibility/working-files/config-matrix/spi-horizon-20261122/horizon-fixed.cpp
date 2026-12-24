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
// Unused simif stream/run entry points intentionally reject in this fixture.
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}
int simif_t::run(simulation_t &){std::abort();}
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
 void write(size_t address,uint32_t value) override {
  if(injectEarlyStep && address==24){write_word(3,1);release();}
  if(injectResponseDelay&&address==24){auto original=value;value=previousResponse;previousResponse=original;}
  write_word(address/4,value);
 }
 uint32_t read(size_t address) override {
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

int main(int argc,char **argv){
 try{
  std::string path,image;bool badEarly=false,badDelay=false,badParams=false,badBinding=false,settle=false,badPoke=false;size_t horizon=0;unsigned address=0,expected=0;
  for(int i=1;i<argc;i++){
   std::string a=argv[i];if(a.find("+pins=")==0)path=a.substr(6);
   if(a.find("+spiflash0=")==0)image=a.substr(11);
   if(a.find("+horizon=")==0)horizon=std::stoul(a.substr(9));
   if(a.find("+address=")==0)address=std::stoul(a.substr(9));
   if(a.find("+expected=")==0)expected=std::stoul(a.substr(10));
   settle|=a=="+settle";badPoke|=a=="+bad-poke";
   badEarly|=a=="+bad-early-step";badDelay|=a=="+bad-response-delay";badParams|=a=="+bad-backend-parameter";badBinding|=a=="+bad-port-binding";
  }
  std::ifstream file(path);require(bool(file),"source pin trace missing");std::vector<frame> frames;frame f;
  while(file>>f.p>>f.q)frames.push_back(f);require(frames.size()==6601,"source pin trace incomplete");
  host io(argc,argv);
  io.arm(6,0,true);io.write_word(5,1);io.wait(8);io.write_word(6,0);io.write_word(3,1);io.release();io.wait(4);io.wait(8);
  require(io.read_word(7)==6&&io.edges==1&&io.logical()==1,"fixture reset/clock bootstrap mismatch");
  std::vector<std::string> args(argv,argv+argc);
  peek_poke_t peek(io,PEEKPOKEBRIDGEMODULE_struct{12,16,32},0,args,
    peek_poke_t::PortMap{{"reset",{20,1}},{spi_flash_host_configs()[0].response,{24,1}}},
    peek_poke_t::PortMap{{spi_flash_host_configs()[0].request,{28,1}}});
  uint64_t serviceCalls=0;
  auto configs=spi_flash_host_configs();
  if(badParams)configs[0].capacity^=4096;
  if(badBinding)configs[0].response="absent_response";
  spi_flash_host_runtime coordinator(peek,args,configs);
  io.trace=&frames;io.factoryTestActive=true;
  io.injectEarlyStep=badEarly;io.injectResponseDelay=badDelay;
  require(horizon>0&&horizon<frames.size(),"invalid source horizon");
  for(size_t i=0;i<horizon;i++){
    bool released=false;
    require(coordinator.advance_one([&](){++serviceCalls;if(!released){io.release();released=true;}return true;}),"unexpected bridge termination");
    require(io.edges==i+2&&io.logical()==i+2,"actual target edge differs from coordinator cycle");
  }
  io.factoryTestActive=false;
  auto edges=io.edges,logical=io.logical();auto credits=coordinator.completed_cycles();
  io.wait(8);require(peek.peek(configs[0].request,false)==frames[horizon].p,"target final pin edge not visible at stopped horizon");
  auto writes=io.writes;
  if(settle){
#ifdef HAVE_SETTLE
    require(coordinator.settle([&](){++serviceCalls;return true;}),"unexpected settle termination");
#else
    throw std::runtime_error("settle unavailable in current runtime");
#endif
  }
  auto reads=io.reads;
  require(coordinator.settle([](){throw std::runtime_error("cached settle unexpectedly serviced bridges");return false;}),"cached settle failed");
  require(io.reads==reads,"cached settle sampled pins twice");
  if(badPoke)peek.poke(configs[0].response,frames[horizon].q,false);
  io.idle(100);
  require(io.edges==edges&&io.logical()==logical&&coordinator.completed_cycles()==credits&&io.writes==writes,"settle issued another target edge,credit or MMIO write");
  std::ifstream output(image,std::ios::binary);output.seekg(address);unsigned got=unsigned(uint8_t(output.get()));
  if(got!=expected){std::fprintf(stderr,"paused horizon=%zu actual_pin=%u address=%u got=%u expected=%u edges=%llu logical=%llu credits=%llu\n",horizon,frames[horizon].p,address,got,expected,(unsigned long long)edges,(unsigned long long)logical,(unsigned long long)credits);throw std::runtime_error("last paused SCK edge did not commit original source image write");}
  std::printf("{\"horizon\":%zu,\"image_byte\":%u,\"actual_target_edges\":%llu,\"logical_cycles\":%llu,\"coordinator_cycles\":%llu,\"settled\":%s,\"no_extra_edge_credit_or_write\":true}\n",horizon,got,(unsigned long long)edges,(unsigned long long)logical,(unsigned long long)credits,settle?"true":"false");
  std::fflush(stdout);
  const auto requestReads=io.requestReads;
  io.arm(frames[horizon+1].p,frames[horizon].q,false);
  bool released=false;
  require(coordinator.advance_one([&](){if(!released){io.release();released=true;}return true;}),"resume terminated");
  require(io.edges==edges+1&&io.logical()==logical+1&&coordinator.completed_cycles()==credits+1,"resume did not consume exactly one credit");
  require(io.requestReads==requestReads,"resume resampled cached pins");
  std::puts("{\"cached_settle_no_reads_or_service\":true,\"resume_exactly_one_edge_and_credit\":true,\"resume_no_duplicate_source_sample\":true}");
  return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI PeekPoke transport: %s\n",e.what());return 1;}
}
