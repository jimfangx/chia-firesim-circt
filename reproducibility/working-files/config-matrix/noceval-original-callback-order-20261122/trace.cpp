#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <stdexcept>
static long long active=-1;
static unsigned position=0;
static bool printed=false;
static std::vector<std::string> order;
static void observe(const char *kind,long long id,long long cycle){
 std::string label=std::string(kind)+":"+std::to_string(id);
 if(cycle!=active){
  if(active>=0){
   if(position!=order.size()||cycle!=active+1)throw std::runtime_error("original NoCEval callback batch incomplete or clock skipped");
   if(!printed){std::fprintf(stderr,"NOCEVAL_CALLBACK_ORDER [");for(unsigned i=0;i<order.size();++i)std::fprintf(stderr,"%s\"%s\"",i?",":"",order[i].c_str());std::fprintf(stderr,"]\n");printed=true;}
  }
  active=cycle;position=0;
 }
 if(!printed)order.push_back(label);
 else if(position>=order.size()||order[position]!=label)throw std::runtime_error("original NoCEval callback execution order changed");
 ++position;
}
extern "C" void guard_ingress_tick(long long,const char*,long long,unsigned char,unsigned char*,unsigned char*,unsigned char*,long long*,long long*);
extern "C" void __real_egress_tick(long long,const char*,long long,unsigned char*,unsigned char,unsigned char,unsigned char,long long,long long,unsigned char*,unsigned char*);
extern "C" void __wrap_ingress_tick(long long id,const char *config,long long cycle,unsigned char ready,unsigned char *valid,unsigned char *head,unsigned char *tail,long long *egress,long long *unique){observe("ingress",id,cycle);guard_ingress_tick(id,config,cycle,ready,valid,head,tail,egress,unique);}
extern "C" void __wrap_egress_tick(long long id,const char *config,long long cycle,unsigned char *ready,unsigned char valid,unsigned char head,unsigned char tail,long long ingress,long long unique,unsigned char *success,unsigned char *fatal){observe("egress",id,cycle);__real_egress_tick(id,config,cycle,ready,valid,head,tail,ingress,unique,success,fatal);}
