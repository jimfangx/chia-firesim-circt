#include "goldengate/FIRRTLModuleEquivalence.h"
#include "goldengate/FPGAManagedControlRouting.h"
#include "llvm/ADT/StringMap.h"
#include "llvm/ADT/StringSet.h"
#include <functional>
#include "goldengate/FPGAManagedTracerVHeader.h"
#include "goldengate/FPGAManagedPrintHeader.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/raw_ostream.h"
using namespace mlir;using namespace circt::firrtl;
static std::string dump(Operation *op){std::string text;llvm::raw_string_ostream out(text);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return text;}
static bool save(StringRef path,StringRef text){std::error_code ec;llvm::raw_fd_ostream out(path,ec);if(ec)return false;out<<text;return true;}
int main(int argc,char **argv){if(argc!=3)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);if(!root)return 2;auto c=*root->getOps<CircuitOp>().begin();FModuleOp wrapper,engine,printWrapper;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedControlRouting"))wrapper=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;if(m.getName()=="GGPrintBridgeHostWrapper")printWrapper=m;}SmallVector<FModuleOp> hosts;for(auto attr:printWrapper->getAttrOfType<ArrayAttr>("goldengate.printHostBindings")){auto row=cast<DictionaryAttr>(attr);auto name=row.getAs<StringAttr>("hostModule").getValue();for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)hosts.push_back(m);}
std::string validationError;
if(failed(goldengate::validateFPGAManagedControlRouting(c,wrapper,true,validationError))){llvm::errs()<<validationError<<'\n';return 5;}
auto before=dump(*root);std::string trace,print,decoder,error;auto result=goldengate::prepareFPGAManagedTracerVHeader(c,wrapper,engine,trace,error);if(failed(result)){llvm::errs()<<error<<'\n';return 1;}result=goldengate::prepareFPGAManagedPrintHeaders(c,wrapper,engine,hosts,print,decoder,error);if(failed(result)){llvm::errs()<<error<<'\n';return 1;}if(before!=dump(*root))return 3;std::string prefix=argv[2];if(!save(prefix+".trace.const.h",trace)||!save(prefix+".print.const.h",print)||!save(prefix+".decoders.h",decoder))return 4;llvm::outs()<<"Real twelve-bank Print/Trace drivers validated without changing IR\n";return 0;}
