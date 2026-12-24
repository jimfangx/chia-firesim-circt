#include "goldengate/FPGAManagedControlRouter.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "llvm/Support/raw_ostream.h"
#include <fstream>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool ok,std::string why){if(!ok)throw std::runtime_error(why);}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
int main(int argc,char **argv){try{
 check(argc==5,"usage: output-mlir address-bits id-bits regions-tsv");
 MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();OpBuilder b(&ctx);auto loc=UnknownLoc::get(&ctx);
 auto root=OwningOpRef<ModuleOp>(ModuleOp::create(loc));b.setInsertionPointToStart(root->getBody());auto c=b.create<CircuitOp>(loc,b.getStringAttr("Harness"));
 b.setInsertionPointToEnd(c.getBodyBlock());auto dummy=b.create<FModuleOp>(loc,b.getStringAttr("Harness"),ConventionAttr::get(&ctx,Convention::Internal),ArrayRef<PortInfo>{});
 c->setAttr("rawAnnotations",b.getArrayAttr({}));
 std::ifstream input(argv[4]);check(bool(input),"cannot open regions");std::vector<std::string> names;std::vector<std::pair<uint64_t,uint64_t>> bounds;std::string name;uint64_t start,size;
 while(input>>name>>start>>size){names.push_back(name);bounds.push_back({start,size});}
 SmallVector<goldengate::ControlMMIORegion> regions;for(unsigned i=0;i<names.size();++i)regions.push_back({names[i],bounds[i].first,bounds[i].second});
 goldengate::FPGAManagedControlRouterOptions p{"NativeControlRouter",unsigned(std::stoul(argv[2])),unsigned(std::stoul(argv[3]))};FModuleOp router;std::string error;
 check(succeeded(goldengate::materializeFPGAManagedControlRouter(c,p,regions,router,error)),error);
 dummy.erase();c.setName(router.getName());check(succeeded(verify(*root)),"router FIRRTL invalid");
 auto before=dump(*root);auto sentinel=router;
 check(failed(goldengate::materializeFPGAManagedControlRouter(c,p,regions,sentinel,error))&&!error.empty()&&sentinel==router&&dump(*root)==before,"repeat router rejection must be atomic");
 std::error_code ec;llvm::raw_fd_ostream out(argv[1],ec);check(!ec,ec.message());out<<dump(*root);return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
