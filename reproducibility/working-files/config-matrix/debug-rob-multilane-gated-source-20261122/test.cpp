#include "access.h"
#include "verilated.h"
#include <cstdio>
#include <cstdint>
#include <string>
#include <vector>
#include <stdexcept>
#include <memory>
#include <algorithm>
static uint64_t mix(uint64_t x){x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);}
static void put(std::vector<uint32_t> &v,unsigned offset,unsigned width,uint64_t x){for(unsigned j=0;j<width;j++){auto &word=v[(offset+j)/32];uint32_t bit=1u<<((offset+j)%32);if((x>>j)&1)word|=bit;else word&=~bit;}}
static std::vector<std::vector<uint32_t>> requests(unsigned cycle,unsigned ticks){
 std::vector<std::vector<uint32_t>> result;
 unsigned traceLane=0,wbLane=0;unsigned lanes=std::count(requestWidths.begin(),requestWidths.end(),873u);
 for(unsigned i=0;i<endpointCount;i++){
  unsigned w=requestWidths[i];std::vector<uint32_t> words((w+31)/32,0);
  bool reset=cycle<3||(cycle>=90&&cycle<94)||(cycle>=161&&cycle<165);
  uint32_t hart=(cycle/127)%2?0x80000000:0;
  put(words,0,1,reset);put(words,1,32,hart);
  if(w==873){
   unsigned id=ticks*lanes+traceLane++;put(words,33,1,ticks%5==1);put(words,34,1,ticks%9==8);put(words,35,64,id);put(words,99,1,cycle<700&&ticks%7!=6);
   for(unsigned k=0;k<8;k++)put(words,99+262+64*k,64,mix(id*17+k+0x900));
   put(words,100,64,mix(id+0x100));put(words,164,64,mix(id+0x200));put(words,228,3,id&7);put(words,231,1,id&1);put(words,232,1,(id>>1)&1);put(words,233,64,mix(id+0x300));put(words,297,64,mix(id+0x400));
  }else if(w==610){
   unsigned delayed=ticks>=7?ticks-7:0;unsigned lane=wbLane++%lanes;unsigned id=delayed*lanes+lane;put(words,33,1,ticks>=7&&cycle<740);put(words,34,64,id);
   for(unsigned k=0;k<8;k++)put(words,98+64*k,64,mix(id*17+k+0xf00+i*0x10000));
  }
  result.push_back(words);
 }
 return result;
}
int main(int argc,char **argv){try{
 bool staged=false,reverse=false,postInputs=false,earlyOutput=false,ignoreGate=false;
 for(int i=1;i<argc;i++){std::string a=argv[i];staged|=a=="+staged";reverse|=a=="+reverse-pop";postInputs|=a=="+post-inputs";earlyOutput|=a=="+early-output";ignoreGate|=a=="+ignore-wb-gate";}
 auto context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);auto dut=std::make_unique<VDebugROBMultiHostTop>(context.get());dut->clocks=0;
 for(unsigned i=0;i<endpointCount;i++)set_request(*dut,i,std::vector<uint32_t>((requestWidths[i]+31)/32,0));dut->eval();std::vector<uint32_t> held(responses(*dut));unsigned ticks=0;
 for(unsigned cycle=0;cycle<1000;cycle++){
  bool tick=cycle%5!=2&&cycle%11!=7;unsigned actualPush=pushMask;if(cycle%3)actualPush&=~(1u<<gatedWB);auto input=requests(cycle,ticks);
  for(unsigned i=0;i<endpointCount;i++)set_request(*dut,i,input[i]);
  if(!staged){
   if(tick){dut->clocks=actualPush|popMask;dut->eval();held=responses(*dut);}
  }else{
   dut->clocks|=popMask;dut->eval();
   if(tick||earlyOutput)held=responses(*dut);
   if(tick){
    if(postInputs)for(unsigned i=0;i<endpointCount;i++)if(requestWidths[i]!=33){auto bad=input[i];put(bad,requestWidths[i]==873?99:33,1,0);set_request(*dut,i,bad);}
    dut->clocks|=ignoreGate?pushMask:actualPush;dut->eval();
   }
  }
  // Pop reset/hart are sampled after the actual posedge, while trace/WB
  // records above represent pre-edge values captured by the target shim.
  if(cycle==89||cycle==160)for(unsigned i:popIndices){put(input[i],0,1,1);set_request(*dut,i,input[i]);}
  if(tick){
   if(staged&&reverse){dut->clocks&=~pushMask;dut->eval();for(auto it=popIndices.rbegin();it!=popIndices.rend();++it){dut->clocks&=~(1u<<*it);dut->eval();}}
   else{dut->clocks=0;dut->eval();}
   ++ticks;
  }
  std::printf("%u %u",cycle,tick);
  for(auto word:held)std::printf(" %08x",word);std::puts("");context->timeInc(1);
 }
 dut->final();dut.reset();Verilated::threadContextp(nullptr);context.reset();return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"DebugROB staged source: %s\n",e.what());return 1;}}
