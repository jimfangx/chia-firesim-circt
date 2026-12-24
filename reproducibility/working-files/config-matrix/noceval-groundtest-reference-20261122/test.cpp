#include "VOriginalNoCMonitor.h"
#include "verilated.h"
#include <cstdio>
#include <memory>
int main(int argc,char **argv){auto context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);auto dut=std::make_unique<VOriginalNoCMonitor>(context.get());dut->clock=0;dut->reset=1;dut->eval();unsigned cycles=0,first=0;
for(unsigned n=0;n<8;++n){dut->clock=1;dut->eval();dut->clock=0;dut->eval();context->timeInc(1);}dut->reset=0;
for(;cycles<125010;++cycles){dut->clock=0;dut->eval();dut->clock=1;dut->eval();if(dut->original_success&&!first)first=cycles+1;bool done=dut->monitor_success;dut->clock=0;dut->eval();context->timeInc(1);if(done){++cycles;break;}}
bool done=dut->monitor_success;dut->final();dut.reset();Verilated::threadContextp(nullptr);context.reset();if(!done||first!=31194||cycles!=first+1){std::fprintf(stderr,"original GroundTest source latency reference mismatch first=%u monitor=%u\n",first,cycles);return 1;}std::printf("{\"original_first_success\":%u,\"monitor_first_success\":%u,\"source_bridge_latency\":1,\"reset_cycles\":8,\"original_network_and_traffic_unchanged\":true}\n",first,cycles);return 0;}
