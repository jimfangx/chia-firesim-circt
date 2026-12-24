#include "VNoCEvalSourceTop.h"
#include "verilated.h"
int main(){VerilatedContext context;context.threads(1);VNoCEvalSourceTop model(&context);model.clock=0;model.eval();model.final();}
