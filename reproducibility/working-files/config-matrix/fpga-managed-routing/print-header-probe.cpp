#include "goldengate/FPGAManagedPrintHeader.h"
#include "goldengate/FPGAManagedControlRouting.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool ok,std::string why){if(!ok)throw std::runtime_error(why);}
static FModuleOp find(CircuitOp c,StringRef name){for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)return m;return {};}
static std::string dump(Operation *op){std::string text;llvm::raw_string_ostream out(text);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return text;}
static void save(StringRef path,StringRef body){std::error_code ec;llvm::raw_fd_ostream out(path,ec);check(!ec,ec.message());out<<body;}
int main(int argc,char **argv){try{
 check(argc==3,"usage: routed-production.mlir output-prefix");MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(root&&succeeded(verify(*root)),"invalid real routed input");auto c=*root->getOps<CircuitOp>().begin();auto wrapper=find(c,c.getName());FModuleOp engine;for(auto m:c.getOps<FModuleOp>())if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;
 auto bound=find(c,"GGPrintBridgeHostWrapper");check(bool(bound),"raw Print registry missing");SmallVector<FModuleOp> hosts;for(auto attr:bound->getAttrOfType<ArrayAttr>("goldengate.printHostBindings")){auto row=cast<DictionaryAttr>(attr);hosts.push_back(find(c,row.getAs<StringAttr>("hostModule").getValue()));}
 check(hosts.size()==1,"selected real header fixture must have one Print host");std::string header,decoder,error;auto before=dump(*root);auto status=goldengate::prepareFPGAManagedPrintHeaders(c,wrapper,engine,hosts,header,decoder,error);check(succeeded(status),error);check(before==dump(*root),"header emission changed actual hardware/annotations");save(std::string(argv[2])+".const.h",header);save(std::string(argv[2])+".decoders.h",decoder);
 unsigned negatives=0;llvm::json::Array failures;
 auto reject=[&](StringRef label,CircuitOp scope,FModuleOp control,FModuleOp selectedEngine,ArrayRef<FModuleOp> selectedHosts){std::string a="allocated sentinel",d="decoder sentinel";auto before=dump(scope);error.clear();check(failed(goldengate::prepareFPGAManagedPrintHeaders(scope,control,selectedEngine,selectedHosts,a,d,error))&&!error.empty()&&a=="allocated sentinel"&&d=="decoder sentinel"&&before==dump(scope),label.str()+" must reject without changing either output or actual IR");failures.push_back(llvm::json::Object{{"case",label},{"diagnostic",error}});++negatives;};
 reject("empty collection",c,wrapper,engine,{});SmallVector<FModuleOp> duplicate{hosts[0],hosts[0]};reject("duplicate collection",c,wrapper,engine,duplicate);
 auto host=hosts[0];auto info=host->getAttrOfType<DictionaryAttr>("goldengate.printHost");auto config=find(c,info.getAs<StringAttr>("configModule").getValue()),mcr=find(c,info.getAs<StringAttr>("mcrModule").getValue());OpBuilder b(&ctx);
 StrictConnectOp readConnect;for(auto op:config.getOps<StrictConnectOp>())if(auto field=op.getDest().getDefiningOp<SubfieldOp>())if(field.getFieldName()=="bits"&&field.getType()==UIntType::get(&ctx,32)){readConnect=op;break;}
 check(bool(readConnect),"real Print register read connection not found");auto old=readConnect.getSrc();b.setInsertionPoint(readConnect);auto wrong=b.create<ConstantOp>(c.getLoc(),UIntType::get(&ctx,32),APInt(32,7));readConnect->setOperand(1,wrong.getResult());reject("Print register read wiring changed",c,wrapper,engine,hosts);readConnect->setOperand(1,old);wrong.erase();
 b.setInsertionPointToStart(mcr.getBodyBlock());auto clock=b.create<AsClockPrimOp>(c.getLoc(),mcr.getArgument(1));mcr.getArgument(0).replaceAllUsesWith(clock.getResult());reject("Print transport clock changed",c,wrapper,engine,hosts);clock.getResult().replaceAllUsesWith(mcr.getArgument(0));clock.erase();
 auto saved=host->getAttr("goldengate.printHost");NamedAttrList changed(info);changed.set("sourceQueueDepth",b.getI64IntegerAttr(6145));host->setAttr("goldengate.printHost",changed.getDictionary(&ctx));reject("Print logical capacity changed",c,wrapper,engine,hosts);host->setAttr("goldengate.printHost",saved);
 // A valid partial control wrapper that binds the engine but leaves Print
 // explicit must not authorize an allocated Print constructor.
 OwningOpRef<CircuitOp> partial(cast<CircuitOp>(c->clone()));auto oldWrapper=find(*partial,wrapper.getName());auto routeInfo=oldWrapper->getAttrOfType<DictionaryAttr>("goldengate.fpgaManagedControlRouting");auto source=routeInfo.getAs<StringAttr>("sourceModule"),router=routeInfo.getAs<StringAttr>("routerModule");oldWrapper.erase();partial->setName(source.getValue());FModuleOp newWrapper;goldengate::FPGAManagedControlRoutingOptions options;options.wrapperName=wrapper.getName().str();options.masterPort="control";options.allowUnbound=true;
 check(succeeded(goldengate::attachFPGAManagedControlRouter(*partial,find(*partial,router.getValue()),{{"FPGAManagedStreamEngine_0","fpga_stream_ctrl"}},options,newWrapper,error)),error);SmallVector<FModuleOp> partialHosts{find(*partial,host.getName())};check(succeeded(goldengate::validateFPGAManagedControlRouting(*partial,newWrapper,false,error)),error);reject("Print allocated bank remains unbound",*partial,newWrapper,find(*partial,engine.getName()),partialHosts);
 // Read expected decoder data directly from retained constructor/layout
 // metadata, independent of the allocated header's emitted C++ arguments.
 llvm::json::Array prints;for(auto attr:info.getAs<ArrayAttr>("records")){auto row=cast<DictionaryAttr>(attr);llvm::json::Array widths;for(auto w:row.getAs<ArrayAttr>("argumentWidths"))widths.push_back(cast<IntegerAttr>(w).getInt());prints.push_back(llvm::json::Object{{"offset",row.getAs<IntegerAttr>("offset").getInt()},{"format",row.getAs<StringAttr>("format").getValue()},{"widths",std::move(widths)}});}
 DictionaryAttr constructor;for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations")){auto row=dyn_cast<DictionaryAttr>(attr);if(row&&row.getAs<StringAttr>("widgetClass")&&row.getAs<StringAttr>("widgetClass").getValue()=="midas.widgets.PrintBridgeModule")constructor=row;}
 check(bool(constructor),"retained real Print constructor missing");auto clockInfo=constructor.getAs<DictionaryAttr>("clockInfo");llvm::json::Object expected{{"index",0},{"stream",1},{"depth",6144},{"mmio",llvm::json::Array{608,612,616,620,624,628}},{"bytes",info.getAs<IntegerAttr>("tokenBytes").getInt()},{"mask",info.getAs<IntegerAttr>("idleCycleMask").getInt()},{"clock",clockInfo.getAs<StringAttr>("name").getValue()},{"multiplier",clockInfo.getAs<IntegerAttr>("multiplier").getInt()},{"divisor",clockInfo.getAs<IntegerAttr>("divisor").getInt()},{"prints",std::move(prints)}};
 llvm::json::Object proof{{"passed",true},{"atomicNegatives",negatives},{"failures",std::move(failures)},{"expectedConstructor",std::move(expected)}};std::string text;llvm::raw_string_ostream out(text);out<<llvm::formatv("{0:2}",llvm::json::Value(std::move(proof)));out.flush();save(std::string(argv[2])+".json",text);check(succeeded(verify(*root)),"real input changed during header tests");llvm::outs()<<"Print allocated driver header verified with "<<negatives<<" atomic negatives\n";return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
