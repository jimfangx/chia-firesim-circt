#include "source_debug_rob.h"
#include "waveforms.h"
#include <cstdio>
int main(int argc,char **argv){try{source_debug_rob backend(argc,argv);unsigned ticks=0;std::vector<std::vector<uint32_t>> held(endpointCount);for(unsigned i:popIndices)held[i].resize(25,0);
for(unsigned cycle=0;cycle<1000;++cycle){bool tick=cycle%5!=2&&cycle%11!=7;auto input=requests(cycle,ticks);auto prepared=backend.prepare(input);if(tick)for(unsigned i:popIndices)held[i]=prepared[i];unsigned active=tick?(pushMask|popMask):0;if(cycle%3)active&=~(1u<<gatedWB);if(cycle==89||cycle==160)for(unsigned i:popIndices)put(input[i],0,1,1);std::vector<bool> events;for(unsigned i=0;i<endpointCount;++i)events.push_back(active&(1u<<i));backend.complete(input,events);if(tick)++ticks;
std::printf("%u %u",cycle,tick);for(unsigned i:popIndices)for(auto word:held[i])std::printf(" %08x",word);std::puts("");}
return 0;}catch(const std::exception &e){std::fprintf(stderr,"source DebugROB backend layouts: %s\n",e.what());return 1;}}
