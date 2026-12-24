#include "goldengate/FPGAManagedControlRouter.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/raw_ostream.h"
using namespace mlir;using namespace circt::firrtl;
int main(int argc,char **argv){
 MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);auto c=*root->getOps<CircuitOp>().begin();FModuleOp actual;for(auto m:c.getOps<FModuleOp>())if(m.getName()=="ProductionControlRouter")actual=m;
 goldengate::FPGAManagedControlRouterOptions p{actual.getName().str(),unsigned(actual->getAttrOfType<IntegerAttr>("goldengate.controlAddressBits").getInt()),unsigned(actual->getAttrOfType<IntegerAttr>("goldengate.controlIDBits").getInt())};SmallVector<goldengate::ControlMMIORegion> regions;for(auto attr:actual->getAttrOfType<ArrayAttr>("goldengate.controlRegions")){auto row=cast<DictionaryAttr>(attr);regions.push_back({row.getAs<StringAttr>("name").getValue(),row.getAs<IntegerAttr>("start").getValue().getZExtValue(),row.getAs<IntegerAttr>("size").getValue().getZExtValue()});}
 OpBuilder b(&ctx);auto scratch=OwningOpRef<ModuleOp>(ModuleOp::create(c.getLoc()));b.setInsertionPointToStart(scratch->getBody());auto scope=b.create<CircuitOp>(c.getLoc(),b.getStringAttr("Seed"));b.setInsertionPointToEnd(scope.getBodyBlock());b.create<FModuleOp>(c.getLoc(),b.getStringAttr("Seed"),ConventionAttr::get(&ctx,Convention::Internal),ArrayRef<PortInfo>{});FModuleOp expected;std::string error;if(failed(goldengate::materializeFPGAManagedControlRouter(scope,p,regions,expected,error))){llvm::errs()<<error;return 1;}
 for(auto name:{p.moduleName,p.moduleName+"Error"}){FModuleOp a,e;for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)a=m;for(auto m:scope.getOps<FModuleOp>())if(m.getName()==name)e=m;SmallVector<Operation *> av,ev;a.walk([&](Operation *op){av.push_back(op);});e.walk([&](Operation *op){ev.push_back(op);});llvm::outs()<<name<<" operations "<<av.size()<<" / "<<ev.size()<<'\n';unsigned shown=0;
 for(unsigned i=0;i<std::min(av.size(),ev.size());++i){if(av[i]->getName()!=ev[i]->getName()){llvm::outs()<<"OP "<<i<<" "<<av[i]->getName()<<" / "<<ev[i]->getName()<<'\n';if(++shown>=12)break;continue;}if(av[i]->getAttrDictionary()!=ev[i]->getAttrDictionary()){llvm::outs()<<"ATTR "<<i<<" "<<av[i]->getName()<<'\n';for(auto attr:av[i]->getAttrs())if(attr.getName().getValue()!="portLocations"&&attr.getValue()!=ev[i]->getAttr(attr.getName()))llvm::outs()<<"actual "<<attr.getName()<<"="<<attr.getValue()<<" expected="<<ev[i]->getAttr(attr.getName())<<'\n';for(auto attr:ev[i]->getAttrs())if(!av[i]->getAttr(attr.getName()))llvm::outs()<<"expected only "<<attr.getName()<<"="<<attr.getValue()<<'\n';if(++shown>=12)break;}}
 }
}
