#include "source_flash.h"
#include <cstdio>
#include <cstring>
#include <fstream>
#include <stdexcept>
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <vector>
int main(int argc,char **argv){
 try{
  std::string image,trace;
  for(int i=1;i<argc;++i){std::string s=argv[i];if(s.find("+spiflash0=")==0)image=s.substr(11);if(s.find("+pins=")==0)trace=s.substr(6);}
  int fd=open(image.c_str(),O_RDONLY);if(fd<0)throw std::runtime_error("oracle image open");
  constexpr size_t size=1048576;
  auto *data=static_cast<unsigned char *>(mmap(nullptr,size,PROT_READ,MAP_SHARED,fd,0));close(fd);
  if(data==MAP_FAILED)throw std::runtime_error("oracle mmap");
  std::vector<unsigned char> initial(data,data+size);
  source_flash flash(argc,argv);std::ifstream input(trace);unsigned p,q,index=0,previous=6;
  while(input>>p>>q){
   auto response=flash.exchange({bool(p&1),bool(p&2),bool(p&4),uint8_t((p>>3)&15),uint8_t((p>>7)&15)});
   if(response.resolved!=q)throw std::runtime_error("oracle source trace mismatch");
   if(std::memcmp(data,initial.data(),size)){
    unsigned address=0;while(data[address]==initial[address])++address;
    if(!(p&1)||(previous&1))throw std::runtime_error("first source memory write is not on SCK rising edge");
    std::printf("{\"frame\":%u,\"address\":%u,\"before\":%u,\"after\":%u,\"rising_pins\":%u,\"previous_pins\":%u}\n",index,address,initial[address],data[address],p,previous);
    munmap(data,size);return 0;
   }
   previous=p;++index;
  }
  throw std::runtime_error("source trace never wrote a changed byte");
 }catch(const std::exception &e){std::fprintf(stderr,"SPI horizon oracle: %s\n",e.what());return 1;}
}
