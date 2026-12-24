#include "spi_flash_host_runtime.h"
#include "core/config.h"
#include <cstdio>
simif_t::simif_t(const TargetConfig &c):config(c){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}
int simif_t::run(simulation_t &){std::abort();}
static TargetConfig config{};
class no_target final:public simif_t {
public:
 no_target():simif_t(config){}
 void write(size_t,uint32_t) override {throw std::runtime_error("unexpected target MMIO during source backend construction");}
 uint32_t read(size_t) override {throw std::runtime_error("unexpected target MMIO during source backend construction");}
};
int main(int argc,char **argv){
 try{
  no_target target;std::vector<std::string> args(argv,argv+argc);
  peek_poke_t pp(target,{12,16,32},0,args,peek_poke_t::PortMap{{"reset",{20,1}},{"response",{24,1}}},peek_poke_t::PortMap{{"request",{28,1}}});
  spi_flash_host_runtime runtime(pp,args,{{"request","response","spiflash0",SOURCE_FLASH_CAPACITY,bool(SOURCE_FLASH_READONLY)}});
  if(runtime.completed_cycles())return 2;
  std::puts("SOURCE_BACKEND_INITIALIZED_ZERO_CYCLES_NO_MMIO");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI startup: %s\n",e.what());return 1;}
}
