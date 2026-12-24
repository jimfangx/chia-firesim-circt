#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
namespace FPGAManagedStreams {
struct StreamParameters {
 std::string name;uint32_t capacity;std::vector<uint64_t> address;
 StreamParameters(std::string n,uint32_t c,uint64_t a,uint64_t b,uint64_t d,uint64_t e,uint64_t f,uint64_t g,uint64_t h):name(n),capacity(c),address{a,b,d,e,f,g,h}{}
};
}
struct FPGAManagedStreamWidget {
 FPGAManagedStreamWidget(int simif,unsigned index,const std::vector<std::string>& args,std::vector<FPGAManagedStreams::StreamParameters> sources) {
  std::cout<<"index\t"<<index<<'\n';
  for(auto s:sources){std::cout<<s.name<<'\t'<<s.capacity;for(auto a:s.address)std::cout<<'\t'<<a;std::cout<<'\n';}
 }
};
struct Registry {void add_widget(FPGAManagedStreamWidget *widget){delete widget;}};
int main(){int simif=0;Registry registry;std::vector<std::string> args;
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "/scratch/jfx/fsim-circt/.local/config-matrix/fpga-managed-control/allocation-cases/production-rocket-print/source-engine.const.h"
}
