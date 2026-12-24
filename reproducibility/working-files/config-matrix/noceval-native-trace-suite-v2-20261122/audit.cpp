#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <stdexcept>
#include <cstring>
static FILE *trace=nullptr;
static uint64_t count=0,last_cycle=0;
static bool complete=false,fatal_seen=false;
static void require(bool ok,const std::string &why){if(!ok)throw std::runtime_error("Native NoCEval original trace: "+why);}
static void put(uint32_t *words,unsigned offset,unsigned width,uint64_t value){for(unsigned i=0;i<width;++i)if((value>>i)&1)words[(offset+i)/32]|=uint32_t(1)<<((offset+i)%32);}
struct expected_event {uint32_t words[17];std::string text;};
static expected_event read_expected(){
 if(!trace){const char *path=std::getenv("NOCEVAL_ORIGINAL_TRACE");require(path,"missing original trace path");trace=std::fopen(path,"rb");require(trace,"open original trace");uint32_t header[2];require(std::fread(header,4,2,trace)==2&&header[0]==0x4e4f4345&&header[1]==1,"trace version");}
 require(!complete,"source callback beyond original network horizon");expected_event e;require(std::fread(e.words,4,17,trace)==17,"truncated original callback");require(e.words[16]<16*1024*1024,"callback output size");e.text.resize(e.words[16]);require(std::fread(e.text.data(),1,e.text.size(),trace)==e.text.size(),"truncated callback output");return e;
}
struct tap {std::ostringstream text;std::streambuf *previous;tap():previous(std::cout.rdbuf(text.rdbuf())){}~tap(){std::cout.rdbuf(previous);std::cout<<text.str();std::cout.flush();}};
static void check(const expected_event &e,unsigned kind,unsigned id,long long cycle,const uint32_t *request,const uint32_t *response,const std::string &text){
 require(e.words[0]==uint32_t(cycle)&&e.words[1]==uint32_t(uint64_t(cycle)>>32)&&e.words[2]==kind&&e.words[3]==id,"callback identity/order/cycle at event "+std::to_string(count));
 for(unsigned i=0;i<7;++i)require(e.words[4+i]==request[i],"native request differs at cycle "+std::to_string(cycle)+" kind "+std::to_string(kind)+" id "+std::to_string(id)+" word "+std::to_string(i));
 for(unsigned i=0;i<5;++i)require(e.words[11+i]==response[i],"source response differs at cycle "+std::to_string(cycle)+" kind "+std::to_string(kind)+" id "+std::to_string(id)+" word "+std::to_string(i));
 require(e.text==text,"source stdout differs at event "+std::to_string(count));++count;last_cycle=cycle;if(kind==1&&(response[0]&4))fatal_seen=true;
 int next=std::fgetc(trace);if(next==EOF){require(std::feof(trace),"trace stream error");complete=true;std::fprintf(stderr,"NOCEVAL_TRACE_VERIFIED {\"events\":%llu,\"last_request_cycle\":%llu,\"fatal_seen\":%s}\n",(unsigned long long)count,(unsigned long long)last_cycle,fatal_seen?"true":"false");}else require(std::ungetc(next,trace)!=EOF,"trace lookahead failed");
}
uint64_t source_audit_events(){return count;}
bool source_audit_complete(){return complete;}
extern "C" void guard_ingress_tick(long long,const char*,long long,unsigned char,unsigned char*,unsigned char*,unsigned char*,long long*,long long*);
extern "C" void __real_egress_tick(long long,const char*,long long,unsigned char*,unsigned char,unsigned char,unsigned char,long long,long long,unsigned char*,unsigned char*);
extern "C" void __wrap_ingress_tick(long long id,const char *config,long long cycle,unsigned char ready,unsigned char *valid,unsigned char *head,unsigned char *tail,long long *egress,long long *unique){
 auto e=read_expected();uint32_t request[7]={},response[5]={};put(request,1,64,uint64_t(cycle));put(request,65,1,ready);std::string text;{tap output;guard_ingress_tick(id,config,cycle,ready,valid,head,tail,egress,unique);text=output.text.str();}put(response,0,1,*valid);put(response,1,1,*head);put(response,2,1,*tail);put(response,3,64,uint64_t(*egress));put(response,67,64,uint64_t(*unique));check(e,0,id,cycle,request,response,text);
}
extern "C" void __wrap_egress_tick(long long id,const char *config,long long cycle,unsigned char *ready,unsigned char valid,unsigned char head,unsigned char tail,long long ingress,long long unique,unsigned char *success,unsigned char *fatal){
 auto e=read_expected();uint32_t request[7]={},response[5]={};put(request,1,64,uint64_t(cycle));put(request,65,1,valid);put(request,66,1,head);put(request,67,1,tail);put(request,68,64,uint64_t(ingress));put(request,132,64,uint64_t(unique));std::string text;{tap output;__real_egress_tick(id,config,cycle,ready,valid,head,tail,ingress,unique,success,fatal);text=output.text.str();}put(response,0,1,*ready);put(response,1,1,*success);put(response,2,1,*fatal);check(e,1,id,cycle,request,response,text);
}
