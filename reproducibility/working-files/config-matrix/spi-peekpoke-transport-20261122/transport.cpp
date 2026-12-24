#include "VTransportTop.h"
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
class host {
 std::unique_ptr<VerilatedContext> context;
 std::unique_ptr<VTransportTop> dut;
 uint32_t seed=0x9b715d23;
 bool nextPending=false,nextAccepted=false;
 uint64_t nextRelease=0,captureRelease=std::numeric_limits<uint64_t>::max();
 unsigned heldNext=6,goldenQ=0,expectedCaptured=0;
 bool sourceReset=true,framePrepared=false;
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t cycles=0,edges=0,captureChecks=0,awStalls=0,wStalls=0,rStalls=0,bStalls=0;
 unsigned writes=0,reads=0;
 host(int argc,char **argv):context(std::make_unique<VerilatedContext>()){
  context->commandArgs(argc,argv);dut=std::make_unique<VTransportTop>(context.get());
  dut->clock=0;dut->hostReset=1;dut->next_p_valid=0;dut->next_p_bits=6;dut->captured_ready=0;
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;dut->ctrl_b_ready=0;dut->ctrl_ar_valid=0;dut->ctrl_r_ready=0;
  dut->ctrl_aw_bits_len=0;dut->ctrl_aw_bits_size=2;dut->ctrl_aw_bits_burst=1;
  dut->ctrl_aw_bits_lock=0;dut->ctrl_aw_bits_cache=0;dut->ctrl_aw_bits_prot=0;dut->ctrl_aw_bits_qos=0;dut->ctrl_aw_bits_region=0;dut->ctrl_aw_bits_user=0;
  dut->ctrl_w_bits_strb=15;dut->ctrl_w_bits_last=1;dut->ctrl_w_bits_user=0;
  dut->ctrl_ar_bits_len=0;dut->ctrl_ar_bits_size=2;dut->ctrl_ar_bits_burst=1;
  dut->ctrl_ar_bits_lock=0;dut->ctrl_ar_bits_cache=0;dut->ctrl_ar_bits_prot=0;dut->ctrl_ar_bits_qos=0;dut->ctrl_ar_bits_region=0;dut->ctrl_ar_bits_user=0;
  for(unsigned i=0;i<6;i++)pulse();dut->hostReset=0;for(unsigned i=0;i<6;i++)pulse();
 }
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 events pulse(){
  dut->clock=0;dut->next_p_valid=nextPending&&cycles>=nextRelease;dut->next_p_bits=heldNext;
  dut->captured_ready=cycles>=captureRelease&&(rnd()%4!=0);dut->eval();
  bool next=dut->next_p_valid&&dut->next_p_ready;
  if(!dut->hostReset&&dut->captured_valid&&dut->captured_ready){require(dut->captured_bits==expectedCaptured,"captured flash response belongs to wrong target cycle");++captureChecks;}
  events e{bool(dut->ctrl_aw_valid&&dut->ctrl_aw_ready),bool(dut->ctrl_w_valid&&dut->ctrl_w_ready),bool(dut->ctrl_b_ready&&dut->ctrl_b_valid),bool(dut->ctrl_ar_valid&&dut->ctrl_ar_ready),bool(dut->ctrl_r_valid&&dut->ctrl_r_ready),dut->ctrl_b_bits_resp,dut->ctrl_r_bits_resp,dut->ctrl_r_bits_data};
  awStalls+=dut->ctrl_aw_valid&&!dut->ctrl_aw_ready;wStalls+=dut->ctrl_w_valid&&!dut->ctrl_w_ready;rStalls+=dut->ctrl_r_valid&&!dut->ctrl_r_ready;bStalls+=dut->ctrl_b_valid&&!dut->ctrl_b_ready;
  dut->clock=1;dut->eval();
  if(next){nextPending=false;nextAccepted=true;}
  if(!dut->hostReset&&dut->actualClock){
   require(framePrepared&&nextAccepted,"unexpected extra target edge or missing command token");
   ++edges;expectedCaptured=sourceReset?0:goldenQ;framePrepared=false;nextAccepted=false;captureRelease=std::numeric_limits<uint64_t>::max();
  }
  dut->clock=0;dut->eval();context->timeInc(1);++cycles;return e;
 }
 void arm(unsigned next,unsigned q,bool reset){
  require(!framePrepared&&!nextPending&&!nextAccepted,"next frame prepared before previous target edge");
  heldNext=next;goldenQ=q;sourceReset=reset;framePrepared=true;nextPending=true;nextRelease=cycles+rnd()%7;
 }
 void release(){captureRelease=cycles+4+rnd()%17;}
 void write(unsigned word,unsigned value){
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
 unsigned read(unsigned word){
  dut->ctrl_ar_bits_addr=word*4;dut->ctrl_ar_bits_id=reads&4095;dut->ctrl_ar_valid=1;dut->ctrl_r_ready=0;
  unsigned count=0;
  while(true){auto e=pulse();require(++count<2000,"AXI AR timeout");if(e.ar)break;}
  dut->ctrl_ar_valid=0;unsigned data=0;
  while(true){dut->ctrl_r_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"AXI R timeout");if(e.r){require(e.rresp==0,"bad AXI read response");data=e.rdata;break;}}
  dut->ctrl_r_ready=0;++reads;return data;
 }
 void wait(unsigned word){for(unsigned i=0;i<2000;i++)if(read(word))return;throw std::runtime_error("PeekPoke synchronization timeout");}
 void idle(unsigned n){while(n--)pulse();}
 uint64_t logical(){return dut->observe_tCycle;}
};
int main(int argc,char **argv){
 try{
  std::string path;bool badEarly=false,badDelay=false;
  for(int i=1;i<argc;i++){
   std::string a=argv[i];if(a.find("+pins=")==0)path=a.substr(6);
   badEarly|=a=="+bad-early-step";badDelay|=a=="+bad-response-delay";
  }
  std::ifstream file(path);require(bool(file),"source pin trace missing");std::vector<frame> frames;frame f;
  while(file>>f.p>>f.q)frames.push_back(f);require(frames.size()==6601,"source pin trace incomplete");
  source_flash flash(argc,argv);flash_request initial{false,true,true,0,0};flash.exchange(initial);
  host io(argc,argv);
  // One explicit target-reset cycle bootstraps the source fixture. No flash
  // operation is scored until its registered output has a defined value.
  io.arm(6,0,true);io.write(5,1);io.wait(8);io.write(6,0);io.write(3,1);io.release();io.wait(4);io.wait(8);
  require(io.read(7)==6&&io.edges==1&&io.logical()==1,"fixture reset/clock bootstrap mismatch");
  unsigned previous=0;
  for(size_t i=0;i<frames.size();i++){
   io.wait(8);auto p=io.read(7);require(p==frames[i].p,"PeekPoke request was stale or skipped a target cycle");
   flash_request request{bool(p&1),bool(p&2),bool(p&4),uint8_t((p>>3)&15),uint8_t((p>>7)&15)};
   auto response=flash.exchange(request);require(response.resolved==frames[i].q,"source model saw wrong pin sequence");
   unsigned next=frames[i+1<frames.size()?i+1:i].p;
   io.arm(next,frames[i].q,false);
   if(badEarly){io.write(3,1);io.release();}
   io.write(5,0);io.write(6,badDelay?previous:response.resolved);
   previous=response.resolved;
   if(!badEarly){io.write(3,1);io.release();}
   io.wait(4);io.wait(8);
   require(io.edges==i+2&&io.logical()==i+2,"target cycle count differs from host pin exchanges");
  }
  io.idle(100);require(io.edges==frames.size()+1,"target advanced without another source response");
  require(io.captureChecks>=frames.size()&&io.writes>19000&&io.reads>25000&&io.rStalls>100&&io.bStalls>100,"insufficient actual MMIO/clock coverage");
  std::printf("{\"source_pin_frames\":%zu,\"actual_target_edges\":%llu,\"host_cycles\":%llu,\"captured_response_checks\":%llu,\"mmio_writes\":%u,\"mmio_reads\":%u,\"aw_stalls\":%llu,\"w_stalls\":%llu,\"r_stalls\":%llu,\"b_stalls\":%llu}\n",frames.size(),(unsigned long long)io.edges,(unsigned long long)io.cycles,(unsigned long long)io.captureChecks,io.writes,io.reads,(unsigned long long)io.awStalls,(unsigned long long)io.wStalls,(unsigned long long)io.rStalls,(unsigned long long)io.bStalls);
  return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI PeekPoke transport: %s\n",e.what());return 1;}
}
