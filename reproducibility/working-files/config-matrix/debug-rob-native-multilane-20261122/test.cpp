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
 bool nextPending=false,nextAccepted=false,armed=false;
 uint64_t release=0;
 std::vector<uint32_t> heldNext=std::vector<uint32_t>((stimulusWidth+31)/32,0),priorResponse=std::vector<uint32_t>(25*popIndices.size(),0);
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t cycles=0,edges=0,shimEdges=0,wbEdges=0,awStalls=0,wStalls=0,rStalls=0,bStalls=0;
 unsigned writes=0,reads=0;bool truncate=false,delay=false;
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
 void write(size_t address,uint32_t value) override {if(address>=24&&address<24+100*popIndices.size()){unsigned index=(address-24)/4;if(delay){auto original=value;value=priorResponse[index];priorResponse[index]=original;}if(truncate&&index%25>=9)value=0;}write_word(address/4,value);}
 uint32_t read(size_t address) override{return read_word(address/4);}
 uint64_t logical(){return dut->observe_tCycle;}
};
class audited_backend : public debug_rob_backend {
 source_debug_rob source;
public:
 unsigned calls=0;std::vector<bool> last;bool ignoreGates=false,dropPop=false;
 audited_backend(int argc,char **argv):source(argc,argv){}
 debug_rob_requests prepare(const debug_rob_requests &r) override{return source.prepare(r);}
 void complete(const debug_rob_requests &r,const std::vector<bool> &e) override{last=e;++calls;auto bad=e;if(ignoreGates)for(unsigned i=0;i<bad.size();++i)bad[i]=true;if(dropPop)for(unsigned i:popIndices)bad[i]=false;source.complete(r,bad);}
};
static std::vector<uint32_t> stimulus(unsigned cycle,unsigned ticks,bool boot=false){auto input=requests(cycle,ticks);std::vector<uint32_t> result((stimulusWidth+31)/32,0);for(unsigned i=0;i<endpointCount;++i)for(unsigned bit=0;bit<requestWidths[i];++bit)put(result,requestOffsets[i]+bit,1,(input[i][bit/32]>>(bit%32))&1);bool tick=!boot&&cycle%5!=2&&cycle%11!=7;put(result,stimulusWidth-2,1,tick);put(result,stimulusWidth-1,1,cycle%3==0);return result;}
int main(int argc,char **argv){try{std::string oracle;bool zero=false;for(int i=1;i<argc;++i){std::string a=argv[i];if(a.find("+oracle=")==0)oracle=a.substr(8);zero|=a=="+zero";}
 std::ifstream file(oracle);require(bool(file),"original source oracle missing");std::vector<std::vector<uint32_t>> expected;for(unsigned cycle=0;cycle<1000;++cycle){unsigned n;file>>std::dec>>n;require(n==cycle,"oracle cycle index");std::vector<uint32_t> row(25*popIndices.size());for(auto &word:row)file>>std::hex>>word;require(bool(file),"oracle incomplete");expected.push_back(row);}
 host io(argc,argv);audited_backend backend(argc,argv);for(int i=1;i<argc;++i){std::string a=argv[i];io.truncate|=a=="+truncate-response";io.delay|=a=="+delay-response";backend.ignoreGates|=a=="+ignore-gates";backend.dropPop|=a=="+drop-pop-negedge";}
 // Initial native output token with every source clock disabled. No original
 // DPI edge or queue event is hidden in this fixture bootstrap.

 peek_poke_t peek(io,PEEKPOKEBRIDGEMODULE_struct{12,16,preciseAddress},0,{},fixture_inputs(),fixture_outputs());debug_rob_cycle_coordinator coor(peek,backend,endpoints());unsigned startupService=0;require(coor.settle([&](){io.idle(2);return ++startupService<1000;}),"initial precise snapshot unavailable without a target STEP");auto baseWrites=io.writes,baseReads=io.reads;require(coor.settle([](){throw std::runtime_error("cached settle serviced bridges");return false;}),"cached settle");require(io.writes==baseWrites&&io.reads==baseReads&&backend.calls==0,"zero-horizon settle changed state");
 unsigned ticks=0,validChecks=0,wbTicks=0;uint64_t services=0;
 for(unsigned cycle=0;cycle<(zero?0u:1000u);++cycle){bool tick=cycle%5!=2&&cycle%11!=7;unsigned mask=tick?(pushMask|popMask):0;if(cycle%3)mask&=~(1u<<gatedWB);io.arm(stimulus(cycle,ticks));require(coor.advance_one([&](){++services;io.idle(2);return true;}),"unexpected bridge termination");require(coor.completed_cycles()==cycle+1&&backend.calls==cycle+1,"source callbacks or target credits duplicated");for(unsigned i=0;i<endpointCount;++i)require(backend.last[i]==bool(mask&(1u<<i)),"clock parity disagrees with literal gated clock");
  std::vector<uint32_t> actual;for(unsigned i:popIndices){mpz_t data;mpz_init(data);peek.peek("captured_"+std::to_string(i),data);std::vector<uint32_t> words(25,0);size_t count=0;mpz_export(words.data(),&count,-1,sizeof(uint32_t),0,0,data);mpz_clear(data);actual.insert(actual.end(),words.begin(),words.end());}if(actual!=expected[cycle]){std::fprintf(stderr,"cycle %u actual valid=%u expected valid=%u\n",cycle,actual[0]&1,expected[cycle][0]&1);throw std::runtime_error("native captured trace differs from original source oracle");}for(unsigned lane=0;lane<popIndices.size();++lane)validChecks+=actual[lane*25]&1;if(tick)++ticks;if(mask&(1u<<gatedWB))++wbTicks;
  require(io.edges==cycle+1&&io.shimEdges==ticks&&io.wbEdges==wbTicks&&io.logical()==cycle+1,"actual source or base clock edge count differs");if(cycle%127==0){auto writes=io.writes,reads=io.reads;require(coor.settle([](){return true;}),"paused settle");io.idle(100);require(io.writes==writes&&io.reads==reads&&io.edges==cycle+1,"paused source horizon added MMIO or target edge");}
 }
 auto edges=io.edges,writes=uint64_t(io.writes);io.idle(100);require(io.edges==edges&&io.writes==writes,"final horizon advanced target");require(zero||validChecks>100,"insufficient valid original traces");std::printf("{\"steps\":%llu,\"actual_target_edges\":%llu,\"source_clock_edges\":%u,\"independent_writeback_edges\":%u,\"valid_trace_checks\":%u,\"full_trace_word_checks\":%u,\"mmio_reads\":%u,\"mmio_writes\":%u,\"host_cycles\":%llu,\"service_calls\":%llu,\"r_stalls\":%llu,\"b_stalls\":%llu,\"zero_horizon_no_write_or_callback\":true,\"cached_settle_no_MMIO\":true,\"final_horizon_no_edge\":true}\n",(unsigned long long)coor.completed_cycles(),(unsigned long long)io.edges,ticks,wbTicks,validChecks,zero?0:unsigned(25000*popIndices.size()),io.reads,io.writes,(unsigned long long)io.cycles,(unsigned long long)services,(unsigned long long)io.rStalls,(unsigned long long)io.bStalls);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"DebugROB native transport: %s\n",e.what());return 1;}}
