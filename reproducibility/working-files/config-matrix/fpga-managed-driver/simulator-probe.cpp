#include "goldengate/VitisSimulator.h"
#include "goldengate/AnnotationClasses.h"
#include "goldengate/AnnotationEmission.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/raw_ostream.h"
#include <map>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static void check(bool yes,const std::string &why){if(!yes)throw std::runtime_error(why);}
int main(int argc,char **argv){try{
 if(argc!=3)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"invalid prehost");auto c=*root->getOps<CircuitOp>().begin();std::map<std::string,std::string> old;for(auto m:c.getOps<FModuleOp>())old[m.getName().str()]=dump(m);std::string error;
 check(succeeded(goldengate::assembleVitisSimulator(c,"ReferenceTarget",error)),error);check(c.getName()=="VitisShim"&&succeeded(verify(*root)),"invalid whole native Vitis composition");unsigned preserved=0;
 for(auto m:c.getOps<FModuleOp>())if(old.count(m.getName().str())){check(old.at(m.getName().str())==dump(m),"changed original target module");++preserved;}check(preserved==old.size(),"omitted original module");
 std::error_code ec;llvm::raw_fd_ostream out(argv[2],ec);check(!ec,ec.message());out<<dump(*root);out.close();auto before=dump(c);check(failed(goldengate::assembleVitisSimulator(c,"ReferenceTarget",error))&&dump(c)==before,"repeated simulator assembly changed source");
 llvm::outs()<<"PASS complete Vitis composition from real pre-host boundary; preserved "<<preserved<<" modules; repeated assembly atomic\n";return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
