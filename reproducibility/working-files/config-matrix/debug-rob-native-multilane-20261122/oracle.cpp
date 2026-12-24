#include "VDebugROBSourceTop.h"
#include "debug_rob_access.h"
#include "waveforms.h"
#include "verilated.h"
#include <cstdio>
#include <memory>
int main(int argc,char **argv){auto context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);auto model=std::make_unique<VDebugROBSourceTop>(context.get());model->clocks=0;for(unsigned i=0;i<endpointCount;++i)debug_rob_set_request(*model,i,std::vector<uint32_t>(28,0));model->eval();auto held=debug_rob_responses(*model);unsigned ticks=0;
for(unsigned cycle=0;cycle<1000;++cycle){bool tick=cycle%5!=2&&cycle%11!=7;auto input=requests(cycle,ticks);for(unsigned i=0;i<endpointCount;++i)debug_rob_set_request(*model,i,input[i]);unsigned active=pushMask|popMask;if(cycle%3)active&=~(1u<<gatedWB);if(tick){model->clocks=active;model->eval();held=debug_rob_responses(*model);model->clocks=0;model->eval();++ticks;}std::printf("%u",cycle);for(unsigned i:popIndices)for(unsigned j=0;j<25;++j)std::printf(" %08x",held[i][j]);std::puts("");context->timeInc(1);}
model->final();model.reset();Verilated::threadContextp(nullptr);context.reset();}
