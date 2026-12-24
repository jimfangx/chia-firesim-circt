#include "bridges/clock.h"
#include "core/widget_registry.h"
#include "core/systematic_scheduler.h"
#include "core/simulation.h"
#include "core/bridge_driver.h"
#include "VTransportTop.h"
#include "source_debug_rob.h"
#include "endpoints.h"
#include "ports.h"
#include "waveforms.h"
#include "core/config.h"
#include <cstdio>
#include <fstream>
#include <memory>
#include <string>
static void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
static TargetConfig fixture_config{};
static std::vector<uint32_t> stimulus(unsigned,unsigned,bool);
class host : public simif_t {
 std::unique_ptr<VerilatedContext> context;
 std::unique_ptr<VTransportTop> dut;
 uint32_t seed=0x9b715d23;
 bool nextPending=false,nextAccepted=false,armed=false;
 uint64_t release=0;
 std::vector<uint32_t> heldNext=std::vector<uint32_t>((stimulusWidth+31)/32,0),priorResponse=std::vector<uint32_t>(25,0);
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t cycles=0,edges=0,shimEdges=0,wbEdges=0,awStalls=0,wStalls=0,rStalls=0,bStalls=0;
 unsigned writes=0,reads=0,nextCycle=0,stimulusTicks=0;bool truncate=false,delay=false,abortPending=false;uint64_t hostLatch=0,targetLatch=0;
 host(int argc,char **argv):simif_t(fixture_config){auto *previous=Verilated::threadContextp();context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);dut=std::make_unique<VTransportTop>(context.get());dut->clock=0;dut->hostReset=1;dut->next_p_valid=0;for(unsigned j=0;j<heldNext.size();++j)dut->next_p_bits[j]=0;
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;dut->ctrl_b_ready=0;dut->ctrl_ar_valid=0;dut->ctrl_r_ready=0;
  dut->ctrl_aw_bits_len=0;dut->ctrl_aw_bits_size=2;dut->ctrl_aw_bits_burst=1;dut->ctrl_aw_bits_lock=0;dut->ctrl_aw_bits_cache=0;dut->ctrl_aw_bits_prot=0;dut->ctrl_aw_bits_qos=0;dut->ctrl_aw_bits_region=0;dut->ctrl_aw_bits_user=0;dut->ctrl_w_bits_strb=15;dut->ctrl_w_bits_last=1;dut->ctrl_w_bits_user=0;
  dut->ctrl_ar_bits_len=0;dut->ctrl_ar_bits_size=2;dut->ctrl_ar_bits_burst=1;dut->ctrl_ar_bits_lock=0;dut->ctrl_ar_bits_cache=0;dut->ctrl_ar_bits_prot=0;dut->ctrl_ar_bits_qos=0;dut->ctrl_ar_bits_region=0;dut->ctrl_ar_bits_user=0;
  for(unsigned i=0;i<6;i++)pulse();dut->hostReset=0;for(unsigned i=0;i<6;i++)pulse();Verilated::threadContextp(previous);
 }
 ~host(){auto *previous=Verilated::threadContextp();Verilated::threadContextp(context.get());dut->final();dut.reset();context.reset();Verilated::threadContextp(previous);}
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 events pulse(){auto *previous=Verilated::threadContextp();Verilated::threadContextp(context.get());
  if(cycles>30000000)throw std::runtime_error("native host-cycle progress bound");
  dut->clock=0;dut->next_p_valid=nextPending&&cycles>=release;for(unsigned j=0;j<heldNext.size();++j)dut->next_p_bits[j]=heldNext[j];dut->eval();bool next=dut->next_p_valid&&dut->next_p_ready;
  events e{bool(dut->ctrl_aw_valid&&dut->ctrl_aw_ready),bool(dut->ctrl_w_valid&&dut->ctrl_w_ready),bool(dut->ctrl_b_ready&&dut->ctrl_b_valid),bool(dut->ctrl_ar_valid&&dut->ctrl_ar_ready),bool(dut->ctrl_r_valid&&dut->ctrl_r_ready),dut->ctrl_b_bits_resp,dut->ctrl_r_bits_resp,dut->ctrl_r_bits_data};
  awStalls+=dut->ctrl_aw_valid&&!dut->ctrl_aw_ready;wStalls+=dut->ctrl_w_valid&&!dut->ctrl_w_ready;rStalls+=dut->ctrl_r_valid&&!dut->ctrl_r_ready;bStalls+=dut->ctrl_b_valid&&!dut->ctrl_b_ready;
  dut->clock=1;dut->eval();if(next){nextPending=false;nextAccepted=true;}
  if(!dut->hostReset&&dut->actualClock){require(armed&&nextAccepted,"extra native target edge or missing stimulus token");++edges;armed=false;nextAccepted=false;}
  if(!dut->hostReset&&dut->shimClock)++shimEdges;if(!dut->hostReset&&dut->wbClock)++wbEdges;
  dut->clock=0;dut->eval();context->timeInc(1);++cycles;Verilated::threadContextp(previous);return e;
 }
 void arm(const std::vector<uint32_t> &next){require(!armed&&!nextPending&&!nextAccepted,"duplicate stimulus token");heldNext=next;armed=true;nextPending=true;release=cycles+4+rnd()%37;}
 void write_word(unsigned word,unsigned value){dut->ctrl_aw_bits_addr=word*4;dut->ctrl_aw_bits_id=writes&4095;dut->ctrl_w_bits_id=writes&4095;dut->ctrl_w_bits_data=value;unsigned awDelay=rnd()%4,wDelay=rnd()%4;bool aw=false,w=false;unsigned count=0;dut->ctrl_b_ready=0;
  while(!aw||!w){dut->ctrl_aw_valid=!aw&&count>=awDelay;dut->ctrl_w_valid=!w&&count>=wDelay;auto e=pulse();aw|=e.aw;w|=e.w;require(++count<2000,"AXI write timeout");}dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;
  while(true){dut->ctrl_b_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI B timeout");if(e.b){require(e.bresp==0,"bad AXI write response");break;}}dut->ctrl_b_ready=0;++writes;
 }
 unsigned read_word(unsigned word){dut->ctrl_ar_bits_addr=word*4;dut->ctrl_ar_bits_id=reads&4095;dut->ctrl_ar_valid=1;dut->ctrl_r_ready=0;unsigned count=0;
  while(true){auto e=pulse();require(++count<2000,"AXI AR timeout");if(e.ar)break;}dut->ctrl_ar_valid=0;unsigned data=0;
  while(true){dut->ctrl_r_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI R timeout");if(e.r){require(e.rresp==0,"bad AXI read response");data=e.rdata;break;}}dut->ctrl_r_ready=0;++reads;return data;
 }
 void wait(unsigned word){for(unsigned i=0;i<2000;i++)if(read_word(word))return;throw std::runtime_error("native synchronization timeout");}
 void idle(unsigned n){while(n--)pulse();}
 void write(size_t address,uint32_t value) override {
  if(address>=4096){if(address==4104)hostLatch=cycles;else if(address==4116)targetLatch=logical();else throw std::runtime_error("unknown monitor write");return;}
  if(address==12){require(value==1,"production source run loop must STEP exactly one cycle");arm(stimulus(nextCycle,stimulusTicks,false));if(abortPending&&nextCycle==13)release=~uint64_t(0);if(nextCycle%5!=2&&nextCycle%11!=7)++stimulusTicks;++nextCycle;}
if(address>=24&&address<124){unsigned index=(address-24)/4;if(delay){auto original=value;value=priorResponse[index];priorResponse[index]=original;}if(truncate&&index>=9)value=0;}write_word(address/4,value);}
 uint32_t read(size_t address) override{if(address>=4096){switch(address){case 4096:return uint32_t(hostLatch);case 4100:return uint32_t(hostLatch>>32);case 4108:return uint32_t(targetLatch);case 4112:return uint32_t(targetLatch>>32);default:throw std::runtime_error("unknown monitor read");}}return read_word(address/4);}
 uint64_t logical(){return dut->observe_tCycle;}
};

static std::vector<uint32_t> stimulus(unsigned cycle,unsigned ticks,bool boot=false){auto input=requests(cycle,ticks);std::vector<uint32_t> result((stimulusWidth+31)/32,0);for(unsigned i=0;i<endpointCount;++i)for(unsigned bit=0;bit<requestWidths[i];++bit)put(result,requestOffsets[i]+bit,1,(input[i][bit/32]>>(bit%32))&1);bool tick=!boot&&cycle%5!=2&&cycle%11!=7;put(result,stimulusWidth-2,1,tick);put(result,stimulusWidth-1,1,cycle%3==0);return result;}

static uint64_t sourcePushCalls=0;
extern "C" void __real_debug_rob_push_trace(int,char,char,long long,char,long long,long long,int,char,char,long long,long long,long long*);
extern "C" void __wrap_debug_rob_push_trace(int h,char sw,char hw,long long tag,char valid,long long addr,long long insn,int priv,char exc,char intr,long long cause,long long tval,long long *data){++sourcePushCalls;__real_debug_rob_push_trace(h,sw,hw,tag,valid,addr,insn,priv,exc,intr,cause,tval,data);}
static unsigned expected_push_calls(unsigned cycles){unsigned n=0;for(unsigned c=0;c<cycles;++c)if(c%5!=2&&c%11!=7&&!(c<3||(c>=90&&c<94)||(c>=161&&c<165)))++n;return n;}
std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
class test_consumer : public bridge_driver_t {
 host &io;peek_poke_t &peek;const std::vector<std::vector<uint32_t>> &expected;bool stop,abortPending,stopped=false;
public:
 static char KIND;unsigned checks=0;
 test_consumer(host &io,peek_poke_t &peek,const std::vector<std::vector<uint32_t>> &expected,bool stop,bool abortPending):bridge_driver_t(io,&KIND),io(io),peek(peek),expected(expected),stop(stop),abortPending(abortPending){}
 void tick() override {
  if(abortPending&&io.nextCycle>=14&&io.edges==13){stopped=true;return;}
  if(io.edges<=checks||!peek.is_done()||!peek.is_precise_peekable())return;
  require(io.edges==checks+1,"production run loop skipped target source horizon");mpz_t data;mpz_init(data);peek.peek("captured",data);std::vector<uint32_t> actual(25,0);size_t count=0;mpz_export(actual.data(),&count,-1,sizeof(uint32_t),0,0,data);mpz_clear(data);require(actual==expected.at(checks),"production driver trace differs from original source oracle");++checks;
  if(stop&&checks==14)stopped=true;
 }
 bool terminate() override{return stopped;}
 int exit_code() override{return 37;}
};
char test_consumer::KIND;
int main(int argc,char **argv){try{
 std::string oracle;bool profile=false,stop=false,abortPending=false,zero=false;for(int i=1;i<argc;++i){std::string a=argv[i];if(a.find("+oracle=")==0)oracle=a.substr(8);profile|=a=="+test-profile";stop|=a=="+test-stop";abortPending|=a=="+test-abort";zero|=a=="+max-cycles=0";}
 std::ifstream file(oracle);require(bool(file),"source oracle missing");std::vector<std::vector<uint32_t>> expected;for(unsigned c=0;c<1000;++c){unsigned n;file>>std::dec>>n;require(n==c,"oracle cycle index");std::vector<uint32_t> row(25);for(auto &word:row)file>>std::hex>>word;require(bool(file),"oracle incomplete");expected.push_back(row);}
 host io(argc,argv);io.abortPending=abortPending;std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;auto *peek=new peek_poke_t(io,PEEKPOKEBRIDGEMODULE_struct{12,16,preciseAddress},0,args,fixture_inputs(),fixture_outputs());registry.add_widget(peek);registry.add_widget(new clockmodule_t(io,CLOCKBRIDGEMODULE_struct{4096,4100,4104,4108,4112,4116},0,args));auto *consumer=new test_consumer(io,*peek,expected,stop,abortPending);registry.add_widget(consumer);
 auto simulation=create_simulation(io,registry,args);auto *scheduler=dynamic_cast<systematic_scheduler_t *>(simulation.get());require(scheduler,"actual scheduler unavailable");unsigned profileChecks=0;if(profile)scheduler->register_task(14,[&](){require(io.edges==14&&consumer->checks==14&&sourcePushCalls==expected_push_calls(14),"profile saw uncommitted source callback");++profileChecks;return uint64_t(10000);});
 int result=simulation->simulation_run();auto edges=io.edges,writes=uint64_t(io.writes),calls=sourcePushCalls;io.idle(100);require(io.edges==edges&&io.writes==writes&&sourcePushCalls==calls,"production final horizon flushed a target edge or source callback");require(result==((stop||abortPending)?37:0),"production source driver lost termination code");require(profileChecks==(profile?1u:0u),"profile task count");
 unsigned want=zero?0:stop?14:abortPending?13:1000;require(io.edges==want&&consumer->checks==want&&io.logical()==want&&sourcePushCalls==expected_push_calls(want),"production final source horizon or original callback count differs");if(zero)require(io.writes==0&&sourcePushCalls==0,"zero-cycle driver published an input or source callback");
 std::printf("{\"target_edges\":%llu,\"original_source_trace_push_callbacks\":%llu,\"trace_checks\":%u,\"profile_checks\":%u,\"exit_code\":%d,\"abort_pending\":%s,\"zero_run_no_write_or_callback\":%s,\"final_horizon_no_edge_or_callback\":true}\n",(unsigned long long)io.edges,(unsigned long long)sourcePushCalls,consumer->checks,profileChecks,result,abortPending?"true":"false",zero?"true":"false");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"DebugROB actual run loop: %s\n",e.what());return 1;}}
