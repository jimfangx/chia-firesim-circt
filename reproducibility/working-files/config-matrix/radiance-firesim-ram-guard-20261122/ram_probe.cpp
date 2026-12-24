#include "VRamProbe.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
int main(int argc,char**argv){Verilated::commandArgs(argc,argv);VRamProbe t;uint32_t rng=0x7ba4319d;auto next=[&](){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;};unsigned previous=0;for(unsigned c=0;c<20064;c++){t.clk=0;t.read=c<64?0:(c==64?1:(next()&1));t.write=c<64?1:(next()&1);t.wren=c<64?15:(next()&15);t.waddr=c<64?c:(next()&63);t.raddr=next()&63;t.wdata=next();t.eval();t.clk=1;t.eval();if(c>=64){std::printf("S %u",c);for(unsigned i=0;i<8;i++)std::printf(" %08x",uint32_t(t.sync_data[i]));std::puts("");}unsigned safe=next()&63;while(safe==t.waddr||safe==previous)safe=(safe+1)&63;t.raddr=safe;t.eval();if(c>=64){std::printf("A %u",c);for(unsigned i=0;i<8;i++)std::printf(" %08x",uint32_t(t.async_data[i]));std::puts("");}previous=t.waddr;}t.final();return 0;}
