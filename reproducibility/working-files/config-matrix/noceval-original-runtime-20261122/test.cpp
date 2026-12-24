#include "VEvalHarness.h"
#include "verilated.h"
#include <cstdio>
#include <memory>
int main(int argc,char **argv){auto context=std::make_unique<VerilatedContext>();context->threads(1);context->commandArgs(argc,argv);auto dut=std::make_unique<VEvalHarness>(context.get());dut->clock=0;dut->reset=1;dut->eval();unsigned cycles=0;
for(unsigned n=0;n<8;++n){dut->clock=1;dut->eval();dut->clock=0;dut->eval();context->timeInc(1);}dut->reset=0;
for(;cycles<125010;++cycles){dut->clock=0;dut->eval();dut->clock=1;dut->eval();bool success=dut->io_success;dut->clock=0;dut->eval();context->timeInc(1);if(success){++cycles;break;}if(context->gotFinish()){std::fprintf(stderr,"original NoCEval finished before success\n");return 1;}}
bool success=dut->io_success;dut->final();dut.reset();Verilated::threadContextp(nullptr);context.reset();if(!success){std::fprintf(stderr,"original NoCEval did not meet its original success criteria\n");return 1;}std::printf("{\"original_noceval_success\":true,\"original_target_cycles\":%u,\"warmup\":5000,\"measurement\":20000,\"drain_timeout\":100000,\"parameters_or_traffic_modified\":false}\n",cycles);return 0;}
