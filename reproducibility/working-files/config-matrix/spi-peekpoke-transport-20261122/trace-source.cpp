#include "source_flash.h"
#include <array>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <stdexcept>
#include <string>
#include <vector>

#ifndef SOURCE_FLASH_CAPACITY
#error exact source capacity required
#endif
#ifndef SOURCE_FLASH_READONLY
#error exact source readonly parameter required
#endif
static void require(bool ok,const char *why){if(!ok)throw std::runtime_error(why);}
static std::ofstream pinTrace;
struct command {uint8_t code;bool read,address4,addressQuad,dataQuad,dummy;};
static constexpr std::array<command,14> commands{{
 {0x03,1,0,0,0,0},{0x0b,1,0,0,0,1},{0x6b,1,0,0,1,1},{0xeb,1,0,1,1,1},
 {0x13,1,1,0,0,0},{0x0c,1,1,0,0,1},{0x6c,1,1,0,1,1},{0xec,1,1,1,1,1},
 {0x02,0,0,0,0,0},{0x32,0,0,0,1,0},{0x38,0,0,1,1,0},
 {0x12,0,1,0,0,0},{0x34,0,1,0,1,0},{0x3e,0,1,1,1,0}
}};
class master {
 source_flash &model;
 uint32_t seed=0x3d79a5b1;
 bool dropFalling,delayResponse;
 flash_response previous{0,0,0};
public:
 flash_request pins{false,true,true,0,0};
 flash_response response{};
 unsigned exchanges=0,repeated=0,rising=0,falling=0,reads=0,writes=0,transactions=0;
 master(source_flash &model,bool dropFalling,bool delayResponse):model(model),dropFalling(dropFalling),delayResponse(delayResponse){commit();}
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 void commit(){
  // Fault controls belong only to this independent test master, never to the
  // source-backed model. Each must be detected by the protocol expectations.
  if(dropFalling&&!pins.sck&&!pins.cs&&!pins.reset)return;
  auto now=model.exchange(pins);++exchanges;
  if(pinTrace)pinTrace<<unsigned(pins.sck|(pins.cs<<1)|(pins.reset<<2)|(pins.data<<3)|(pins.drive<<7))<<" "<<unsigned(now.resolved)<<"\n";
  response=delayResponse?previous:now;previous=now;
  require(!(pins.drive&response.drive),"unexpected flash/controller drive contention");
  unsigned stalls=rnd()%5;
  for(unsigned i=0;i<stalls;i++){
   auto again=model.exchange(pins);++repeated;
   require(again.resolved==now.resolved&&again.data==now.data&&again.drive==now.drive,
           "unchanged pins advanced original flash state during host stall");
  }
 }
 void begin(){pins.sck=0;pins.cs=1;pins.reset=0;pins.drive=0;commit();pins.cs=0;commit();++transactions;}
 void end(){pins.cs=1;pins.sck=0;pins.drive=0;commit();require(response.drive==0,"CS did not disable flash drive immediately");}
 void pulse(uint8_t symbol,uint8_t mask){
  pins.sck=0;pins.data=symbol;pins.drive=mask;commit();
  pins.sck=1;commit();++rising;pins.sck=0;commit();++falling;
 }
 void send(uint32_t value,unsigned bits,bool quad){
  unsigned width=quad?4:1;uint8_t mask=quad?15:1;
  for(int offset=int(bits-width);offset>=0;offset-=width)pulse((value>>offset)&mask,mask);
 }
 void header(const command &cmd,uint32_t address){begin();send(cmd.code,8,false);send(address,cmd.address4?32:24,cmd.addressQuad);}
 uint8_t receive(bool quad){
  unsigned width=quad?4:1;uint8_t value=0;pins.drive=0;
  for(unsigned bit=0;bit<8;bit+=width){
   pins.sck=1;commit();++rising;
   require(response.drive==(quad?15:2),"flash output drive/edge differs from source read protocol");
   uint8_t part=quad?(response.resolved&15):((response.resolved>>1)&1);
   value=(value<<width)|part;
   pins.sck=0;commit();++falling;
  }
  ++reads;return value;
 }
};
int main(int argc,char **argv){
 try{
  bool badFall=false,badDelay=false;std::string filename;
  for(int i=1;i<argc;i++){
   std::string a=argv[i];if(a.find("+trace=")==0){pinTrace.open(a.substr(7));require(bool(pinTrace),"trace output failed");}
   if(a=="+drop-falling")badFall=true;if(a=="+response-delay")badDelay=true;
   if(a.find("+spiflash0=")==0)filename=a.substr(11);
  }
  source_flash model(argc,argv);master bus(model,badFall,badDelay);
  // Initial eval above executes the ORIGINAL required-plusarg and capacity
  // checks. They must reject before this test's independent expected image.
  require(!filename.empty(),"original source accepted missing image plusarg");
  std::ifstream input(filename,std::ios::binary);require(bool(input),"cannot open expected source image");
  std::vector<uint8_t> expected((std::istreambuf_iterator<char>(input)),{});
  constexpr uint32_t capacity=SOURCE_FLASH_CAPACITY;constexpr bool readonly=SOURCE_FLASH_READONLY;
  auto address=[&](uint32_t a){return a&(capacity-1);};
  auto byte=[&](uint32_t a){auto p=address(a);return p<expected.size()?expected[p]:uint8_t(0);};
  unsigned commandsTested=0,readonlyWrites=0,zeroTail=0,wrapBytes=0,abortCS=0,abortReset=0;
  auto read=[&](const command &cmd,uint32_t start,unsigned count){
   bus.header(cmd,start);bus.pins.drive=0;bus.commit();
   if(cmd.dummy)for(int i=0;i<8;i++)bus.pulse(0,0);
   if(!cmd.address4)start&=0xffffff;
   for(unsigned i=0;i<count;i++){
    uint32_t a=start+i;auto got=bus.receive(cmd.dataQuad);
    require(got==byte(a),"source flash read data differs from independent image");
    zeroTail+=address(a)>=expected.size();wrapBytes+=address(a)<address(start);
   }
   bus.end();
  };
  for(const auto &cmd:commands){
   uint32_t start=cmd.address4?capacity-4:(readonly?4092:capacity-4);
   if(cmd.read)read(cmd,start,16);
   else{
    bus.header(cmd,start);
    for(unsigned i=0;i<12;i++){
     uint8_t data=uint8_t(0xa7+i*29+cmd.code);bus.send(data,8,cmd.dataQuad);++bus.writes;
     if(!readonly)expected[address(start+i)]=data;else ++readonlyWrites;
    }
    bus.end();
    read(commands[cmd.address4?4:0],start,16);
   }
   ++commandsTested;
  }
  // Legal source reset/CS events while SCK is held high must abort immediately
  // and leave already-written flash memory intact. Do not clock extra bits.
  auto write=commands[8];uint32_t probe=16;
  bus.header(write,probe);bus.send(0xa,4,false);bus.pins.sck=1;bus.commit();++bus.rising;
  bus.pins.cs=1;bus.commit();require(bus.response.drive==0,"asynchronous CS reset failed");++abortCS;
  bus.pins.sck=0;bus.commit();read(commands[0],probe,8);
  bus.header(commands[0],probe);bus.pins.drive=0;bus.pins.sck=1;bus.commit();++bus.rising;
  bus.pins.reset=1;bus.commit();require(bus.response.drive==0,"asynchronous reset failed");++abortReset;
  bus.pins.cs=1;bus.pins.sck=0;bus.commit();bus.pins.reset=0;bus.commit();read(commands[0],probe,8);
  // Source intentionally has no JEDEC/register reads: preserve ERROR behavior.
  bus.begin();bus.send(0x9f,8,false);bus.pins.drive=0;
  for(unsigned i=0;i<32;i++){bus.pulse(0,0);require(bus.response.drive==0,"unsupported command unexpectedly drove data");}bus.end();
  std::ifstream persisted(filename,std::ios::binary);std::vector<uint8_t> actual((std::istreambuf_iterator<char>(persisted)),{});
  require(actual==expected,"source mmap writes/read-only behavior did not persist to image");
  require(commandsTested==14&&bus.reads>=224&&bus.writes==72&&bus.repeated>1000&&abortCS==1&&abortReset==1,
          "insufficient source protocol coverage");
  if(readonly)require(readonlyWrites==72&&zeroTail>20,"read-only short-image coverage missing");
  require(wrapBytes>20,"capacity wrap coverage missing");
  std::printf("{\"commands\":%u,\"bytes_read\":%u,\"write_bytes_sent\":%u,\"readonly_writes_ignored\":%u,\"zero_tail_reads\":%u,\"capacity_wrap_bytes\":%u,\"async_cs_aborts\":%u,\"async_reset_aborts\":%u,\"pin_exchanges\":%u,\"identical_pin_replays\":%u,\"sck_rising_edges\":%u,\"sck_falling_edges\":%u,\"capacity_bytes\":%u,\"readonly\":%s}\n",
    commandsTested,bus.reads,bus.writes,readonlyWrites,zeroTail,wrapBytes,abortCS,abortReset,bus.exchanges,bus.repeated,bus.rising,bus.falling,capacity,readonly?"true":"false");
  return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"source flash protocol: %s\n",e.what());return 1;}
}
