#include "goldengate/SimulatorRTL.h"
#include "circt/Dialect/FIRRTL/FIRRTLOps.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/raw_ostream.h"
#include <string>
using namespace mlir;
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
int main(int argc,char **argv){
 if(argc!=3)return 2;MLIRContext ctx;ctx.disableMultithreading();ctx.loadDialect<circt::firrtl::FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);if(!root)return 3;auto before=dump(*root);std::string error;
 if(failed(goldengate::emitSimulatorRTL(*root,argv[1],argv[2],error))){llvm::errs()<<error<<'\n';return 1;}
 if(before!=dump(*root)){llvm::errs()<<"RTL emission changed source IR\n";return 4;}llvm::outs()<<"PASS actual simulator RTL emitter on complete Vitis physical graph\n";return 0;
}
