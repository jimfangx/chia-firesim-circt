#include "goldengate/FPGAManagedTracerVHeader.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/raw_ostream.h"
using namespace mlir;using namespace circt::firrtl;
int main(int argc,char **argv){MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);auto c=*root->getOps<CircuitOp>().begin();FModuleOp wrapper,engine,token;for(auto m:c.getOps<FModuleOp>()){if(m.getName()==c.getName())wrapper=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;if(m.getName()=="GGTracerVTokenWrapper")token=m;}
std::string output,error;auto result=goldengate::prepareFPGAManagedTracerVHeader(c,wrapper,engine,output,error);llvm::outs()<<"positive "<<succeeded(result)<<" "<<error<<'\n';llvm::outs().flush();OpBuilder b(&ctx);
for(StringRef name:{"valid","iaddr","insn"}){StrictConnectOp selected;for(auto op:token.getOps<StrictConnectOp>())if(auto f=op.getDest().getDefiningOp<SubfieldOp>())if(f.getFieldName()==name&&f.getInput()==token.getArgument(token.getNumPorts()-1))selected=op;auto old=selected.getSrc();b.setInsertionPoint(selected);auto type=cast<UIntType>(selected.getDest().getType());auto zero=b.create<ConstantOp>(c.getLoc(),type,APInt(*type.getWidth(),0));selected->setOperand(1,zero.getResult());output="sentinel";error.clear();result=goldengate::prepareFPGAManagedTracerVHeader(c,wrapper,engine,output,error);llvm::outs()<<name<<" failed="<<failed(result)<<" output_preserved="<<(output=="sentinel")<<" error="<<error<<'\n';llvm::outs().flush();selected->setOperand(1,old);zero.erase();}return 0;}
