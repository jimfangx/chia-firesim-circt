#include "Vtb.h"
#include "Vtb___024root.h"
#include "verilated.h"
#include <iostream>
#include <memory>
int main(int argc,char **argv){
 auto context=std::make_unique<VerilatedContext>();context->commandArgs(argc,argv);auto model=std::make_unique<Vtb>(context.get());unsigned last=~0u;
 while(!context->gotFinish()&&context->time()<24000){model->eval();auto &s=*model->rootp;auto cycle=s.tb__DOT__cycles;
  if(cycle/500!=last){last=cycle/500;std::cout<<"cycle="<<cycle<<" B="<<s.tb__DOT__ctrlB<<" R="<<s.tb__DOT__ctrlR<<" ar="<<unsigned(s.tb__DOT__ctrl_ar_valid)<<" araddr="<<s.tb__DOT__ctrl_ar_bits_addr<<" aw="<<unsigned(s.tb__DOT__ctrl_aw_valid)<<" awaddr="<<s.tb__DOT__ctrl_aw_bits_addr<<" generating="<<unsigned(s.tb__DOT__generating)<<" produced="<<s.tb__DOT__produced[0]<<","<<s.tb__DOT__produced[1]<<" written="<<s.tb__DOT__written[0]<<","<<s.tb__DOT__written[1]<<" init="<<unsigned(s.tb__DOT__golden__DOT__FPGAManagedStreamEngine_0__DOT__TRACERVBRIDGEMODULE_0_to_cpu_stream_doneInit)<<","<<unsigned(s.tb__DOT__golden__DOT__FPGAManagedStreamEngine_0__DOT__PRINTBRIDGEMODULE_0_to_cpu_stream_doneInit)<<'\n';}
  if(!model->eventsPending())break;context->time(model->nextTimeSlot());
 }
 model->final();return 0;
}
