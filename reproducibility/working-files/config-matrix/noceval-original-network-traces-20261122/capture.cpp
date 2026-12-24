#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <stdexcept>
static void put(uint32_t *words,unsigned offset,unsigned width,uint64_t value){for(unsigned i=0;i<width;++i)if((value>>i)&1)words[(offset+i)/32]|=uint32_t(1)<<((offset+i)%32);}
struct tap {
 std::ostringstream contents;std::streambuf *previous;
 tap():previous(std::cout.rdbuf(contents.rdbuf())){}
 ~tap(){std::cout.rdbuf(previous);std::cout<<contents.str();std::cout.flush();}
};
static void emit(unsigned kind,unsigned id,long long cycle,const uint32_t *request,const uint32_t *response,const std::string &text){
 static FILE *file=nullptr;
 if(!file){const char *path=std::getenv("NOCEVAL_TRACE_FILE");if(!path)throw std::runtime_error("NoCEval trace destination missing");file=std::fopen(path,"wb");if(!file)throw std::runtime_error("NoCEval trace open failed");uint32_t header[2]={0x4e4f4345,1};if(std::fwrite(header,4,2,file)!=2)throw std::runtime_error("NoCEval trace header write failed");}
 uint32_t event[17]={uint32_t(cycle),uint32_t(uint64_t(cycle)>>32),kind,id};for(unsigned i=0;i<7;++i)event[4+i]=request[i];for(unsigned i=0;i<5;++i)event[11+i]=response[i];event[16]=text.size();
 if(std::fwrite(event,4,17,file)!=17||std::fwrite(text.data(),1,text.size(),file)!=text.size()||std::fflush(file))throw std::runtime_error("NoCEval trace write failed");
}
extern "C" void guard_ingress_tick(long long,const char*,long long,unsigned char,unsigned char*,unsigned char*,unsigned char*,long long*,long long*);
extern "C" void __real_egress_tick(long long,const char*,long long,unsigned char*,unsigned char,unsigned char,unsigned char,long long,long long,unsigned char*,unsigned char*);
extern "C" void __wrap_ingress_tick(long long id,const char *config,long long cycle,unsigned char ready,unsigned char *valid,unsigned char *head,unsigned char *tail,long long *egress,long long *unique){
 uint32_t request[7]={},response[5]={};put(request,1,64,uint64_t(cycle));put(request,65,1,ready);std::string text;
 {tap output;guard_ingress_tick(id,config,cycle,ready,valid,head,tail,egress,unique);text=output.contents.str();}
 put(response,0,1,*valid);put(response,1,1,*head);put(response,2,1,*tail);put(response,3,64,uint64_t(*egress));put(response,67,64,uint64_t(*unique));emit(0,id,cycle,request,response,text);
}
extern "C" void __wrap_egress_tick(long long id,const char *config,long long cycle,unsigned char *ready,unsigned char valid,unsigned char head,unsigned char tail,long long ingress,long long unique,unsigned char *success,unsigned char *fatal){
 uint32_t request[7]={},response[5]={};put(request,1,64,uint64_t(cycle));put(request,65,1,valid);put(request,66,1,head);put(request,67,1,tail);put(request,68,64,uint64_t(ingress));put(request,132,64,uint64_t(unique));std::string text;
 {tap output;__real_egress_tick(id,config,cycle,ready,valid,head,tail,ingress,unique,success,fatal);text=output.contents.str();}
 put(response,0,1,*ready);put(response,1,1,*success);put(response,2,1,*fatal);emit(1,id,cycle,request,response,text);
}
