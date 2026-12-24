#pragma once
#include "shape.h"
#include <cstdint>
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
