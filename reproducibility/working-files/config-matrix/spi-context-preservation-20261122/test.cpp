#include "source_flash.h"
#include <cstdio>
#include <stdexcept>
static void check(VerilatedContext *caller,const char *stage){
 if(Verilated::threadContextp()!=caller)throw std::runtime_error(stage);
}
int main(int argc,char **argv){
 try{
  auto caller=std::make_unique<VerilatedContext>();caller->threads(1);caller->commandArgs(argc,argv);
  Verilated::threadContextp(caller.get());
  {
   source_flash backend(argc,argv);check(caller.get(),"source constructor changed caller Verilator context");
   for(unsigned i=0;i<100;++i){backend.exchange({false,true,true,0,0});check(caller.get(),"source evaluation changed caller Verilator context");}
  }
  check(caller.get(),"source destruction changed caller Verilator context");
  Verilated::threadContextp(nullptr);caller.reset();std::puts("CALLER_CONTEXT_PRESERVED_CONSTRUCTION_EVAL_DESTRUCTION");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI context preservation: %s\n",e.what());return 1;}
}
