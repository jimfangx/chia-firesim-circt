#include "VControllerTop.h"
#include "layout.h"
#include "VSourceController.h"
#include "spi_flash_host_runtime.h"
#include "core/config.h"
#include <array>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <limits>
#include <stdexcept>

using u128=unsigned __int128;
static void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
template<std::size_t N> static void wide(VlWide<N> &a,u128 n){for(unsigned i=0;i<N;++i)a[i]=uint32_t(n>>(32*i));}
template<std::size_t N> static u128 wide(const VlWide<N> &a){u128 n=0;for(unsigned i=0;i<N;++i)n|=u128(a[i])<<(32*i);return n;}
static uint64_t bits(u128 value,unsigned low,unsigned width){return uint64_t(value>>low)&(width==64?~uint64_t(0):(uint64_t(1)<<width)-1);}
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}
int simif_t::run(simulation_t &){std::abort();}
static TargetConfig fixture_config{};

class host final:public simif_t {
 std::unique_ptr<VerilatedContext> context,refContext;
 std::unique_ptr<VControllerTop> dut;
 std::unique_ptr<VSourceController> ref;
 uint32_t seed=0x91b3a62d;
 bool active=false,comparable=false,primed=false,gotCtrl=false,gotMem=false,gotEpoch=false;
 std::array<uint64_t,5> releases{};
 unsigned ratio=2;
 uint64_t deadline=0;
 bool reset=false;
 u128 currentCtrl=0;
 uint64_t currentMem=0;
 bool ctrlReady=true,memReady=true;
 std::array<uint32_t,16> delayed{};
 unsigned delayedIndex=0;
 struct events {bool aw,w,b,ar,r;unsigned bresp,rresp,rdata;};
public:
 uint64_t cycles=0,baseEdges=0,periphEdges=0,outputChecks=0,pinChecks=0,serviceCalls=0,rStalls=0,bStalls=0,invalidPayloads=0;
 uint64_t rises=0,falls=0;
 unsigned writes=0,reads=0,previousPins=6;
 bool badDelay=false;
 u128 lastCtrl=0;uint64_t lastMem=0;
 host(int argc,char **argv,unsigned ratio):simif_t(fixture_config),ratio(ratio){
  refContext=std::make_unique<VerilatedContext>();refContext->threads(1);refContext->commandArgs(argc,argv);
  ref=std::make_unique<VSourceController>(refContext.get());ref->clock=0;ref->periphClock=0;ref->hostClock=0;ref->hostReset=0;ref->reset=0;ref->response=0;ref->ctrlDReady=1;ref->memDReady=1;ref->memA=0;wide(ref->ctrlA,0);ref->eval();
  context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);dut=std::make_unique<VControllerTop>(context.get());
  dut->clock=0;dut->hostReset=1;dut->tick_valid=1;dut->tick_bits=3;
  dut->reset_valid=0;dut->ctrlA_valid=0;dut->ctrlDReady_valid=0;dut->memA_valid=0;dut->memDReady_valid=0;
  dut->ctrlR_ready=0;dut->memR_ready=0;dut->epoch_ready=0;
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;dut->ctrl_b_ready=0;dut->ctrl_ar_valid=0;dut->ctrl_r_ready=0;
  dut->ctrl_aw_bits_len=0;dut->ctrl_aw_bits_size=2;dut->ctrl_aw_bits_burst=1;
  dut->ctrl_aw_bits_lock=0;dut->ctrl_aw_bits_cache=0;dut->ctrl_aw_bits_prot=0;dut->ctrl_aw_bits_qos=0;dut->ctrl_aw_bits_region=0;dut->ctrl_aw_bits_user=0;
  dut->ctrl_w_bits_strb=15;dut->ctrl_w_bits_last=1;dut->ctrl_w_bits_user=0;
  dut->ctrl_ar_bits_len=0;dut->ctrl_ar_bits_size=2;dut->ctrl_ar_bits_burst=1;
  dut->ctrl_ar_bits_lock=0;dut->ctrl_ar_bits_cache=0;dut->ctrl_ar_bits_prot=0;dut->ctrl_ar_bits_qos=0;dut->ctrl_ar_bits_region=0;dut->ctrl_ar_bits_user=0;
  for(unsigned i=0;i<6;++i)pulse();dut->hostReset=0;
 }
 ~host(){
  Verilated::threadContextp(context.get());dut->final();dut.reset();Verilated::threadContextp(nullptr);context.reset();
  Verilated::threadContextp(refContext.get());ref->final();ref.reset();Verilated::threadContextp(nullptr);refContext.reset();
 }
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 bool enabled(uint64_t index)const{return ratio==1||index%ratio==0;}
 void evalRef(){Verilated::threadContextp(refContext.get());ref->eval();}
 void arm(u128 ctrl,uint64_t mem,bool ctrlD,bool memD,bool targetReset){
  require(!active,"new target frame before previous edge");
  active=true;comparable=false;gotCtrl=gotMem=gotEpoch=false;currentCtrl=ctrl;currentMem=mem;ctrlReady=ctrlD;memReady=memD;reset=targetReset;
  for(auto &release:releases)release=cycles+rnd()%7;deadline=cycles+20000;
  wide(ref->ctrlA,ctrl);ref->memA=mem;ref->ctrlDReady=ctrlD;ref->memDReady=memD;ref->reset=targetReset;evalRef();
  if(primed)dut->tick_bits=enabled(baseEdges+1)?3:1;
 }
 events pulse(){
  if(active)require(cycles<deadline,"original-controller frame made no progress within bounded protocol cycles");
  Verilated::threadContextp(context.get());dut->clock=0;
  dut->reset_valid=active&&cycles>=releases[0];dut->reset_bits=dut->reset_valid?reset:!reset;
  dut->ctrlA_valid=active&&cycles>=releases[1];wide(dut->ctrlA_bits,dut->ctrlA_valid?currentCtrl:~currentCtrl);
  dut->ctrlDReady_valid=active&&cycles>=releases[2];dut->ctrlDReady_bits=dut->ctrlDReady_valid?ctrlReady:!ctrlReady;
  dut->memA_valid=active&&cycles>=releases[3];dut->memA_bits=dut->memA_valid?currentMem:~currentMem;
  dut->memDReady_valid=active&&cycles>=releases[4];dut->memDReady_bits=dut->memDReady_valid?memReady:!memReady;
  invalidPayloads+=!dut->reset_valid+!dut->ctrlA_valid+!dut->ctrlDReady_valid+!dut->memA_valid+!dut->memDReady_valid;
  dut->ctrlR_ready=active&&comparable&&!gotCtrl&&rnd()%4!=0;
  dut->memR_ready=active&&comparable&&!gotMem&&rnd()%4!=0;
  dut->epoch_ready=active&&comparable&&!gotEpoch&&rnd()%4!=0;
  dut->eval();
  if(!dut->hostReset&&dut->ctrlR_valid&&dut->ctrlR_ready){require(wide(dut->ctrlR_bits)==wide(ref->ctrlR),"native TileLink control response differs from original controller");lastCtrl=wide(dut->ctrlR_bits);gotCtrl=true;++outputChecks;}
  if(!dut->hostReset&&dut->memR_valid&&dut->memR_ready){require(dut->memR_bits==ref->memR,"native XIP memory response differs from original controller");lastMem=dut->memR_bits;gotMem=true;++outputChecks;}
  if(!dut->hostReset&&dut->epoch_valid&&dut->epoch_ready){require(dut->epoch_bits==ref->epoch,"native reference-clock epoch differs");gotEpoch=true;++outputChecks;}
  bool tick=dut->tick_valid&&dut->tick_ready;
  events e{bool(dut->ctrl_aw_valid&&dut->ctrl_aw_ready),bool(dut->ctrl_w_valid&&dut->ctrl_w_ready),bool(dut->ctrl_b_ready&&dut->ctrl_b_valid),bool(dut->ctrl_ar_valid&&dut->ctrl_ar_ready),bool(dut->ctrl_r_valid&&dut->ctrl_r_ready),dut->ctrl_b_bits_resp,dut->ctrl_r_bits_resp,dut->ctrl_r_bits_data};
  rStalls+=dut->ctrl_r_valid&&!dut->ctrl_r_ready;bStalls+=dut->ctrl_b_valid&&!dut->ctrl_b_ready;
  dut->clock=1;dut->eval();
  if(!dut->hostReset&&dut->actualBaseClock){
    require(active&&comparable&&gotCtrl&&gotMem&&gotEpoch,"extra native base edge or missing source-backed response");
    require(bool(dut->actualPeriphClock)==enabled(baseEdges),"native peripheral clock ratio or phase differs");
    ref->clock=1;ref->periphClock=dut->actualPeriphClock;evalRef();
    ref->clock=0;ref->periphClock=0;evalRef();
    periphEdges+=dut->actualPeriphClock;++baseEdges;active=false;
  } else if(!dut->hostReset&&tick&&!primed){
    primed=true;dut->tick_bits=enabled(baseEdges+1)?3:1;
  }
  Verilated::threadContextp(context.get());dut->clock=0;dut->eval();context->timeInc(1);refContext->timeInc(1);++cycles;
  if(cycles%200000==0)std::fprintf(stderr,"controller host=%llu base=%llu peripheral=%llu\n",(unsigned long long)cycles,(unsigned long long)baseEdges,(unsigned long long)periphEdges);
  return e;
 }
 void write_word(unsigned word,unsigned value){
  dut->ctrl_aw_bits_addr=word*4;dut->ctrl_aw_bits_id=writes&4095;dut->ctrl_w_bits_id=writes&4095;dut->ctrl_w_bits_data=value;
  unsigned ad=rnd()%4,wd=rnd()%4;bool aw=false,w=false;unsigned count=0;dut->ctrl_b_ready=0;
  while(!aw||!w){dut->ctrl_aw_valid=!aw&&count>=ad;dut->ctrl_w_valid=!w&&count>=wd;auto e=pulse();aw|=e.aw;w|=e.w;require(++count<2000,"native AXI AW/W stalled");}
  dut->ctrl_aw_valid=0;dut->ctrl_w_valid=0;
  while(true){dut->ctrl_b_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"native AXI B stalled");if(e.b){require(!e.bresp,"native AXI bad B response");break;}}
  dut->ctrl_b_ready=0;++writes;
 }
 unsigned read_word(unsigned word){
  dut->ctrl_ar_bits_addr=word*4;dut->ctrl_ar_bits_id=reads&4095;dut->ctrl_ar_valid=1;dut->ctrl_r_ready=0;unsigned count=0;
  while(true){auto e=pulse();require(++count<2000,"native AXI AR stalled");if(e.ar)break;}dut->ctrl_ar_valid=0;
  unsigned value=0;while(true){dut->ctrl_r_ready=rnd()%3!=0;auto e=pulse();require(++count<4000,"native AXI R stalled");if(e.r){require(!e.rresp,"native AXI bad R response");value=e.rdata;break;}}
  dut->ctrl_r_ready=0;++reads;return value;
 }
 void write(size_t address,uint32_t value) override {
  if(address==24){
    ref->response=value;evalRef();comparable=true;
    if(badDelay){auto old=delayed[delayedIndex++%delayed.size()];delayed[(delayedIndex-1)%delayed.size()]=value;value=old;}
  }
  write_word(address/4,value);
 }
 uint32_t read(size_t address) override {
  auto value=read_word(address/4);
  if(address==28){
    require(active&&value==ref->request,"native SPI pin request differs from original controller");
    ++pinChecks;if((previousPins&1)!=(value&1)){if(value&1)++rises;else ++falls;}previousPins=value;
  }
  return value;
 }
 void idle_host(unsigned n){while(n--)pulse();}
 bool frame_done()const{return !active;}
};

struct command {uint8_t code;bool read,address4,addressQuad,dataQuad,dummy;};
static constexpr std::array<command,14> commands{{
 {0x03,1,0,0,0,0},{0x0b,1,0,0,0,1},{0x6b,1,0,0,1,1},{0xeb,1,0,1,1,1},
 {0x13,1,1,0,0,0},{0x0c,1,1,0,0,1},{0x6c,1,1,0,1,1},{0xec,1,1,1,1,1},
 {0x02,0,0,0,0,0},{0x32,0,0,0,1,0},{0x38,0,0,1,1,0},
 {0x12,0,1,0,0,0},{0x34,0,1,0,1,0},{0x3e,0,1,1,1,0}
}};

class master {
 host &io;spi_flash_host_runtime &runtime;
 unsigned tag=0;
public:
 uint64_t cycles=0,controlTransactions=0,memoryTransactions=0;
 master(host &io,spi_flash_host_runtime &runtime):io(io),runtime(runtime){}
 bool step(u128 ctrl=0,uint64_t mem=0,bool reset=false){
  bool enable=io.enabled(io.baseEdges);
  auto edges=io.baseEdges;
  io.arm(ctrl,mem,true,true,reset);
  require(runtime.advance_one([&](){++io.serviceCalls;return true;}),"unexpected bridge termination");
  require(io.frame_done()&&io.baseEdges==edges+1,"PeekPoke STEP did not advance exactly one native base cycle");
  ++cycles;return enable;
 }
 void idle(unsigned n){while(n--)step();}
 void reset(){for(unsigned i=0;i<12;++i)step(0,0,true);idle(12);}
 uint64_t control(unsigned reg,bool read,uint32_t value=0){
  unsigned id=(++tag*17)&((1u<<CTRL_SOURCE_WIDTH)-1);unsigned shift=(reg&7)*8;
  u128 a=1|(u128(read?4:0)<<1)|(u128(2)<<7)|(u128(id)<<9)|(u128(0x10030000u+reg)<<CTRL_A_ADDRESS_LSB)|(u128(15u<<(reg&7))<<CTRL_A_MASK_LSB)|(u128(uint64_t(value)<<shift)<<CTRL_A_DATA_LSB);
  bool accepted=false;
  for(unsigned count=0;count<20000;++count){
    bool enable=step(accepted?0:a);auto r=io.lastCtrl;
    if(enable&&!accepted&&bits(r,0,1))accepted=true;
    if(enable&&bits(r,1,1)){
      require(accepted&&bits(r,9,CTRL_SOURCE_WIDTH)==id&&!bits(r,CTRL_D_DENIED_LSB,1)&&!bits(r,CTRL_D_CORRUPT_LSB,1),"TileLink control transaction/source/error mismatch");
      require(bits(r,2,3)==unsigned(read?1:0),"TileLink control response opcode mismatch");
      ++controlTransactions;return bits(r,CTRL_D_DATA_LSB,64)>>shift;
    }
  }
  throw std::runtime_error("original SPI controller control transaction stalled");
 }
 void put(unsigned reg,uint32_t value){control(reg,false,value);}
 uint32_t get(unsigned reg){return control(reg,true);}
 uint8_t memory(uint32_t address){
  unsigned id=(++tag*13)&((1u<<MEM_SOURCE_WIDTH)-1);
  uint64_t a=1|(uint64_t(4)<<1)|(uint64_t(id)<<8)|(uint64_t(0x20000000u+address)<<MEM_A_ADDRESS_LSB)|(uint64_t(1)<<MEM_A_MASK_LSB);
  bool accepted=false;
  for(unsigned count=0;count<20000;++count){
    bool enable=step(0,accepted?0:a);uint64_t r=io.lastMem;
    if(enable&&!accepted&&(r&1))accepted=true;
    if(enable&&(r&2)){
      require(accepted&&((r>>8)&((1u<<MEM_SOURCE_WIDTH)-1))==id&&!((r>>MEM_D_DENIED_LSB)&1)&&!(r>>MEM_D_CORRUPT_LSB),"TileLink XIP source/error mismatch");
      require(((r>>2)&7)==1,"TileLink XIP response opcode mismatch");++memoryTransactions;return(r>>MEM_D_DATA_LSB)&255;
    }
  }
  throw std::runtime_error("original SPI XIP transaction stalled");
 }
 void configure(const command &c){
  put(0x60,0);idle(256);
  put(0x64,(1u|((c.address4?4u:3u)<<1)|((c.dummy?8u:0u)<<4))|(((c.addressQuad?2u:0u)<<2|(c.dataQuad?2u:0u)<<4)<<8)|(uint32_t(c.code)<<16));
  put(0x60,1);
 }
 void tx(uint8_t byte){require(!(get(0x48)>>31),"source controller TX FIFO unexpectedly full");put(0x48,byte);idle(512);}
 void write(const command &c,uint32_t address,const std::vector<uint8_t> &bytes){
  put(0x60,0);idle(256);put(0x18,2);put(0x40,(8u<<16)|8u);tx(c.code);
  put(0x40,(8u<<16)|8u|(c.addressQuad?2u:0u));
  for(int shift=(c.address4?24:16);shift>=0;shift-=8)tx(address>>shift);
  put(0x40,(8u<<16)|8u|(c.dataQuad?2u:0u));for(auto byte:bytes)tx(byte);
  put(0x18,0);idle(512);
 }
};

int main(int argc,char **argv){
 try{
  unsigned ratio=2;bool bad=false;std::string image;
  for(int i=1;i<argc;++i){std::string s=argv[i];if(s=="+ratio=1")ratio=1;if(s=="+bad-response-delay")bad=true;if(s.find("+spiflash0=")==0)image=s.substr(11);}
  require(!image.empty(),"source image required");std::ifstream input(image,std::ios::binary);require(bool(input),"source image unreadable");
  std::vector<uint8_t> expected((std::istreambuf_iterator<char>(input)),{});
  std::vector<std::string> args(argv,argv+argc);host io(argc,argv,ratio);io.badDelay=bad;
  peek_poke_t pp(io,{12,16,32},0,args,peek_poke_t::PortMap{{"reset",{20,1}},{"response",{24,1}}},peek_poke_t::PortMap{{"request",{28,1}}});
  spi_flash_host_runtime runtime(pp,args,{{"request","response","spiflash0",SOURCE_FLASH_CAPACITY,bool(SOURCE_FLASH_READONLY)}});
  master bus(io,runtime);bus.reset();
  require(bus.get(0)==3&&bus.get(0x3c)==3&&bus.get(0x60)==1,"original SPI controller reset registers differ");
  auto byte=[&](uint32_t a){a&=SOURCE_FLASH_CAPACITY-1;return a<expected.size()?expected[a]:uint8_t(0);};
  unsigned commandsChecked=0,readChecks=0,writeBytes=0;
  for(unsigned i=0;i<8;++i){const auto &c=commands[i];bus.configure(c);uint32_t address=0x20+i*0x40;for(unsigned j=0;j<3;++j){auto got=bus.memory(address+j);if(got!=byte(address+j)){std::fprintf(stderr,"XIP opcode=%02x address=%x got=%02x expected=%02x\n",c.code,address+j,got,byte(address+j));throw std::runtime_error("original controller XIP read differs from image");}++readChecks;}++commandsChecked;}
  for(unsigned i=8;i<14;++i){uint32_t address=0x400+(i-8)*0x20;std::vector<uint8_t> bytes{uint8_t(0x39+i),uint8_t(0xc5-i),uint8_t(i*7)};bus.write(commands[i],address,bytes);writeBytes+=bytes.size();if(!SOURCE_FLASH_READONLY)for(unsigned j=0;j<bytes.size();++j)expected[address+j]=bytes[j];bus.configure(commands[0]);for(unsigned j=0;j<bytes.size();++j){require(bus.memory(address+j)==byte(address+j),"original controller program/readback differs from source image semantics");++readChecks;}++commandsChecked;}
  bus.reset();bus.configure(commands[0]);require(bus.memory(0x400)==byte(0x400),"source memory did not persist across original-controller reset");++readChecks;
  require(runtime.completed_cycles()==bus.cycles&&io.baseEdges==bus.cycles&&io.periphEdges==(ratio==1?bus.cycles:(bus.cycles+1)/2),"physical controller clocks differ from cycle credits");
  auto edges=io.baseEdges;io.idle_host(100);require(io.baseEdges==edges,"native controller advanced after host stopped");
  require(commandsChecked==14&&readChecks==43&&io.outputChecks==bus.cycles*3&&io.pinChecks==bus.cycles,"controller/source protocol coverage incomplete");
  std::printf("{\"commands\":%u,\"image_read_checks\":%u,\"write_bytes\":%u,\"base_cycles\":%llu,\"peripheral_edges\":%llu,\"native_output_checks\":%llu,\"pin_checks\":%llu,\"host_cycles\":%llu,\"control_transactions\":%llu,\"memory_transactions\":%llu,\"sck_rises\":%llu,\"sck_falls\":%llu,\"ratio\":%u}\n",commandsChecked,readChecks,writeBytes,(unsigned long long)bus.cycles,(unsigned long long)io.periphEdges,(unsigned long long)io.outputChecks,(unsigned long long)io.pinChecks,(unsigned long long)io.cycles,(unsigned long long)bus.controlTransactions,(unsigned long long)bus.memoryTransactions,(unsigned long long)io.rises,(unsigned long long)io.falls,ratio);
  std::fflush(stdout);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"Original SPI controller: %s\n",e.what());return 1;}
}
