#include "goldengate/TracerVTokenEngine.h"
#include "goldengate/TracerVConfig.h"
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "llvm/Support/raw_ostream.h"
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool ok,const std::string &why){if(!ok)throw std::runtime_error(why);}
int main(int argc,char **argv){try{
  check(argc==2,"usage: output-directory");MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();unsigned cases=0;
  for(unsigned pc:{32,40,63})for(unsigned retire:{1,2,4,8})for(unsigned insn:{16,32}){
    OpBuilder b(&ctx);auto loc=UnknownLoc::get(&ctx);OwningOpRef<ModuleOp> root=ModuleOp::create(loc);b.setInsertionPointToStart(root->getBody());auto c=b.create<CircuitOp>(loc,b.getStringAttr("Seed"));
    auto key=b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr("firechip.bridgeinterfaces.TraceBundleWidths")),b.getNamedAttr("retireWidth",b.getI64IntegerAttr(retire)),b.getNamedAttr("iaddrWidth",b.getI64IntegerAttr(pc)),b.getNamedAttr("insnWidth",b.getI64IntegerAttr(insn)),b.getNamedAttr("causeWidth",b.getI64IntegerAttr(64)),b.getNamedAttr("tvalWidth",b.getI64IntegerAttr(pc)),b.getNamedAttr("wdataWidth",retire%2?Attribute(b.getUnitAttr()):Attribute(b.getI64IntegerAttr(64)))});
    goldengate::TracerVConfig config;check(config.parse(key),"fixture constructor unsupported");auto bit=UIntType::get(&ctx,1);SmallVector<PortInfo> ports{{b.getStringAttr("hostClock"),ClockType::get(&ctx),Direction::In},{b.getStringAttr("hostReset"),bit,Direction::In}};SmallVector<NamedAttribute> mapping;SmallVector<Attribute> annotations;
    for(unsigned i=0;i<config.names.size();++i){auto local="channel_"+std::to_string(i),global="global_"+std::to_string(i);auto token=BundleType::get(&ctx,{{b.getStringAttr("ready"),true,bit},{b.getStringAttr("valid"),false,bit},{b.getStringAttr("bits"),false,UIntType::get(&ctx,config.widths[i])}});ports.push_back({b.getStringAttr(local),token,i>=config.inputs()?Direction::In:Direction::Out});mapping.push_back(b.getNamedAttr(config.names[i],b.getStringAttr(global)));auto endpoint=b.getArrayAttr({b.getStringAttr("~Seed|Seed>"+local+".bits")});auto empty=b.getArrayAttr({});annotations.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::ChannelConnection)),b.getNamedAttr("globalName",b.getStringAttr(global)),b.getNamedAttr("channelInfo",b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::PipeChannel)),b.getNamedAttr("latency",b.getI64IntegerAttr(1))})),b.getNamedAttr("sources",i>=config.inputs()?empty:endpoint),b.getNamedAttr("sinks",i>=config.inputs()?endpoint:empty)}));}
    annotations.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::BridgeIO)),b.getNamedAttr("widgetClass",b.getStringAttr("firechip.goldengateimplementations.TracerVBridgeModule")),b.getNamedAttr("widgetConstructorKey",key),b.getNamedAttr("target",b.getStringAttr("~Seed|Seed>channel_0")),b.getNamedAttr("channelMapping",b.getDictionaryAttr(mapping))}));c->setAttr("rawAnnotations",b.getArrayAttr(annotations));b.setInsertionPointToEnd(c.getBodyBlock());b.create<FModuleOp>(loc,b.getStringAttr("Seed"),ConventionAttr::get(&ctx,Convention::Internal),ports);
    std::string error;auto result=goldengate::attachTracerVTokenEngine(c,"Seed",error);check(succeeded(result),error);result=goldengate::addTracerVTriggerConfig(c,error);check(succeeded(result),error);check(succeeded(verify(*root)),"generated source fixture is invalid");FModuleOp bank;for(auto module:c.getOps<FModuleOp>())if(module.getName()=="GGTracerVTriggerConfig")bank=module;check(bool(bank),"no generated bank");
    std::string name=std::string(argv[1])+"/pc"+std::to_string(pc)+"-retire"+std::to_string(retire)+"-insn"+std::to_string(insn)+".mlir";std::error_code ec;llvm::raw_fd_ostream out(name,ec);check(!ec,ec.message());bank->print(out,OpPrintingFlags().useLocalScope().assumeVerified());++cases;
  }
  llvm::outs()<<"generated "<<cases<<" constructor variants\n";return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
