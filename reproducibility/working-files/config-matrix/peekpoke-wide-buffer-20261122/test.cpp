#include "bridges/peek_poke.h"
#include "core/config.h"
#include <cstdlib>
#include <cstdio>
#include <map>
#include <vector>
#include <stdexcept>
static std::map<void *,size_t> blocks;
static unsigned frees=0;
static void *allocate(size_t size){void *p=std::malloc(size);if(!p)std::abort();blocks[p]=size;return p;}
static void release(void *p,size_t size){if(!p)return;auto it=blocks.find(p);if(it==blocks.end()||it->second!=size)std::abort();blocks.erase(it);++frees;std::free(p);}
static void *resize(void *p,size_t old,size_t size){if(!p)return allocate(size);auto it=blocks.find(p);if(it==blocks.end()||it->second!=old)std::abort();blocks.erase(it);void *q=std::realloc(p,size);if(!q)std::abort();blocks[q]=size;return q;}
simif_t::simif_t(const TargetConfig &config):config(config){}
simif_t::~simif_t()=default;
CPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}
FPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}
int simif_t::run(simulation_t &){std::abort();}
static TargetConfig config{};
class mmio : public simif_t {
public:
 std::vector<uint32_t> words;unsigned writes=0;
 mmio():simif_t(config),words(25,0){}
 void write(size_t address,uint32_t value) override {if(address<256||address>=356||address%4)throw std::runtime_error("wrong wide poke MMIO address");words[(address-256)/4]=value;++writes;}
 uint32_t read(size_t address) override {return words.at((address-256)/4);}
};
int main(){try{
 mp_set_memory_functions(allocate,resize,release);mmio io;std::vector<std::string> args;
 peek_poke_t pp(io,PEEKPOKEBRIDGEMODULE_struct{12,16,20},0,args,{{"response",{256,25}}},{{"request",{256,25}}});
 mpz_t value,result;mpz_inits(value,result,nullptr);mpz_setbit(value,773);mpz_setbit(value,511);mpz_setbit(value,32);mpz_setbit(value,0);
 pp.poke("response",value);pp.peek("request",result);
 if(mpz_cmp(value,result))throw std::runtime_error("wide PeekPoke lost a 774-bit payload");
 const auto baseline=blocks.size();const auto initialFrees=frees;
 for(unsigned i=0;i<1000;i++){
  pp.poke("response",value);pp.peek("request",result);
  if(mpz_cmp(value,result))throw std::runtime_error("wide PeekPoke payload changed");
 }
 if(blocks.size()!=baseline||frees-initialFrees!=1000)throw std::runtime_error("multiword poke leaked mpz_export buffer");
 // Preserve the existing zero-padding and low-word truncation behavior too.
 mpz_set_ui(value,0);pp.poke("response",value);for(auto w:io.words)if(w)throw std::runtime_error("zero poke retained old words");
 mpz_setbit(value,900);mpz_setbit(value,33);pp.poke("response",value);for(unsigned i=0;i<25;i++)if(io.words[i]!=(i==1?2u:0u))throw std::runtime_error("wide truncation or padding changed");
 mpz_clears(value,result,nullptr);if(!blocks.empty())throw std::runtime_error("GMP allocation still live after clear");
 std::printf("{\"repeated_774bit_roundtrips\":1001,\"MMIO_writes\":%u,\"custom_GMP_allocator_balanced\":true,\"zero_padding_and_truncation_retained\":true}\n",io.writes);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"wide PeekPoke: %s\n",e.what());return 1;}}
