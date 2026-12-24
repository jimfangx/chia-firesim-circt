#include "VHeaderProbe.h"
#include "verilated.h"
extern int source_value();
int main(){VHeaderProbe m;if(source_value()!=8)return 1;for(unsigned i=0;i<256;++i){m.I=i;m.eval();if(m.O!=((i+8)&255))return 2;}m.final();return 0;}
