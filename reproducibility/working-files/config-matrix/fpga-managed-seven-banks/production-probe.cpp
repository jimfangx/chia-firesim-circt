#include "goldengate/SingleClockBridge.h"
#include "goldengate/ResetPulseBridge.h"
#include "goldengate/UARTSerialEngine.h"
#include "goldengate/PeekPokeCycleEngine.h"
#include "goldengate/ClockBridgeControl.h"
#include "goldengate/FPGAManagedControlRouting.h"
#include "goldengate/FPGAManagedControl.h"
#include "goldengate/FPGAManagedBridgeCatalog.h"
#include "goldengate/ControlCatalog.h"
#include "goldengate/PrintBridgePayload.h"
#include "goldengate/TracerVTokenEngine.h"
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include <chrono>
#include <cstdlib>
#include <map>
using namespace mlir;
using namespace circt::firrtl;
static void check(bool ok, const std::string &why) {
  if (!ok) { llvm::errs()<<why<<'\n'; std::exit(1); }
}
static void save(StringRef path, StringRef body) {
  std::error_code ec;llvm::raw_fd_ostream out(path,ec);check(!ec,ec.message());out<<body;
}
int main(int argc,char **argv) {
  if(argc!=4)return 2;
  auto start=std::chrono::steady_clock::now();
  auto progress=[&](StringRef step){llvm::outs()<<step<<" seconds="<<std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count()<<'\n';llvm::outs().flush();};
  MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();
  auto root=parseSourceFile<ModuleOp>(argv[1],&ctx),reference=parseSourceFile<ModuleOp>(argv[2],&ctx);
  check(root&&reference&&succeeded(verify(*root))&&succeeded(verify(*reference)),"invalid reference IR");
  auto c=*root->getOps<CircuitOp>().begin(),ref=*reference->getOps<CircuitOp>().begin();
  OpBuilder b(&ctx);std::string error;
  // Capture source FPGATop registration order independently, before native
  // mapping or control catalog allocation can affect the annotations.
  SmallVector<std::string> expected{"SimulationMaster_0"};
  std::map<std::string,unsigned> ids;
  for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations")) {
    auto row=dyn_cast<DictionaryAttr>(attr);
    if(!row||row.getAs<StringAttr>("class")!=goldengate::AnnotationClasses::BridgeIO)continue;
    auto full=row.getAs<StringAttr>("widgetClass").getValue();auto cls=full.drop_front(full.rfind('.')+1).str();
    expected.push_back(cls+"_"+std::to_string(ids[cls]++));
  }
  expected.push_back("LoadMemWidget_0");expected.push_back("FPGAManagedStreamEngine_0");
  progress("parsed");
  SmallVector<FModuleOp> payloads,stages,controls,hosts;
  check(succeeded(goldengate::materializePrintBridgePayloads(c,payloads,error)),error);
  check(succeeded(goldengate::materializePrintBridgeTokenStages(c,payloads,stages,error)),error);
  check(succeeded(goldengate::materializePrintBridgeControls(c,payloads,stages,controls,error)),error);
  check(succeeded(goldengate::materializeUnbufferedPrintBridgeHosts(c,controls,25,12,hosts,error)),error);
  check(!hosts.empty(),"reference must exercise actual synthesized Print sources");
  check(succeeded(goldengate::bindUnbufferedPrintBridgeHosts(c,hosts,error)),error);
  auto stage=[&](StringRef label,LogicalResult result){check(succeeded(result),label.str()+": "+error);check(succeeded(verify(*root)),label.str()+" invalid FIRRTL");progress(label);};
  stage("clock-producer",goldengate::addClockBridge(c,error));
  stage("clock-control",goldengate::mapClockBridgeControl(c,25,12,error));
  stage("reset-producer",goldengate::addResetPulseBridge(c,error));
  stage("reset-control",goldengate::mapResetPulseBridgeControl(c,25,12,error));
  c->setAttr("goldengate.uartEnabled",b.getBoolAttr(true));c->setAttr("goldengate.tsiEnabled",b.getBoolAttr(true));
  stage("uart-serial",goldengate::addUARTSerialEngine(c,error));
  stage("uart-byte-queues",goldengate::addUARTByteQueues(c,error));
  stage("uart-mmio",goldengate::addUARTMMIOBank(c,error));
  stage("uart-control",goldengate::mapUARTBridgeControl(c,25,12,error));
  stage("peek-poke-cycle",goldengate::addPeekPokeCycleEngine(c,error));
  stage("peek-poke-mmio",goldengate::addPeekPokeMMIOBank(c,error));
  stage("peek-poke-control",goldengate::mapPeekPokeBridgeControl(c,25,12,error));

  check(succeeded(goldengate::attachTracerVTokenEngine(c,c.getName(),error)),error);
  check(succeeded(goldengate::addTracerVTriggerConfig(c,error)),error);
  check(succeeded(goldengate::mapTracerVBridgeControl(c,25,12,error)),error);
  progress("raw-producers");
  FModuleOp engine;goldengate::FPGAManagedBridgeOptions opts;opts.controlAddressBits=25;opts.controlIDBits=12;
  check(succeeded(goldengate::mapFPGAManagedBridgeSources(c,opts,engine,error)),error);
  progress("mapped");
  {
    FModuleOp actual,expected;
    for(auto module:c.getOps<FModuleOp>())if(module.getName()=="GGTracerVMCRFile")actual=module;
    for(auto module:ref.getOps<FModuleOp>())if(module.getName()=="GGTracerVMCRFile")expected=module;
    check(actual&&expected,"MCR diagnostics need both definitions");
    SmallVector<Operation *> lhs,rhs;actual->walk([&](Operation *op){lhs.push_back(op);});expected->walk([&](Operation *op){rhs.push_back(op);});
    llvm::outs()<<"MCR operations "<<lhs.size()<<" / "<<rhs.size()<<'\n';unsigned mismatches=0;
    for(unsigned i=0;i<std::min(lhs.size(),rhs.size());++i){
      if(lhs[i]->getName()!=rhs[i]->getName())llvm::outs()<<"OP "<<i<<' '<<lhs[i]->getName()<<" / "<<rhs[i]->getName()<<'\n';
      for(auto item:lhs[i]->getAttrs())if(item.getName().getValue()!="portLocations"&&item.getValue()!=rhs[i]->getAttr(item.getName())){
        llvm::outs()<<"ATTR "<<i<<' '<<lhs[i]->getName()<<' '<<item.getName()<<" actual="<<item.getValue()<<" expected="<<rhs[i]->getAttr(item.getName())<<'\n';if(++mismatches>=10)break;
      }
      for(auto item:rhs[i]->getAttrs())if(item.getName().getValue()!="portLocations"&&!lhs[i]->hasAttr(item.getName()))llvm::outs()<<"EXPECTED ATTR "<<i<<' '<<rhs[i]->getName()<<' '<<item.getName()<<'='<<item.getValue()<<'\n';
      if(mismatches>=10)break;
    }
    llvm::outs().flush();
  }
  check(succeeded(goldengate::importRocketControlCatalog(c,ref,error)),error);
  progress("imported-real-banks");
  SmallVector<goldengate::ControlMMIOWidget> widgets;
  SmallVector<goldengate::ControlMMIORegion> regions;
  check(succeeded(goldengate::allocateFPGAManagedControlMMIORegions(c,engine,25,widgets,regions,error)),error);
  check(widgets.size()==expected.size(),"registration length differs from original source annotations");
  for(unsigned i=0;i<widgets.size();++i)check(widgets[i].name==expected[i],"source registration order differs at "+std::to_string(i));
  progress("allocated");
  std::string registration,sourceRows,regionRows;llvm::raw_string_ostream reg(registration),src(sourceRows),rr(regionRows);
  llvm::json::Array catalog,map;
  for(auto w:widgets){catalog.push_back(llvm::json::Object{{"name",w.name},{"registerCount",w.registerCount}});if(w.name!="FPGAManagedStreamEngine_0")reg<<w.name<<'\t'<<w.registerCount<<'\n';}
  for(auto r:regions){map.push_back(llvm::json::Object{{"name",r.name},{"start",r.start},{"size",r.size}});rr<<r.name<<'\t'<<r.start<<'\t'<<r.size<<'\n';}
  goldengate::FPGAManagedStreamEngineParameters parameters;
  check(succeeded(goldengate::validateFPGAManagedStreamEngineBinding(c,engine,parameters,error)),error);
  for(auto s:parameters.sources)src<<s.name<<'\t'<<s.depth<<'\n';
  reg.flush();src.flush();rr.flush();
  std::string prefix=argv[3];save(prefix+".registration.tsv",registration);save(prefix+".sources.tsv",sourceRows);save(prefix+".regions.tsv",regionRows);
  FModuleOp router;
  check(succeeded(goldengate::materializeFPGAManagedControlRouter(c,{"ProductionControlRouter",25,12},regions,router,error)),error);
  auto bound=[&](){for(auto m:c.getOps<FModuleOp>())if(m.getName()=="GGPrintBridgeHostWrapper")return m;return FModuleOp{};}();
  check(bool(bound),"real Print wrapper missing");auto printBindings=bound->getAttrOfType<ArrayAttr>("goldengate.printHostBindings");check(bool(printBindings),"real Print binding catalog missing");
  SmallVector<goldengate::ControlWidgetPort> selected{{"FPGAManagedStreamEngine_0","fpga_stream_ctrl"},{"TracerVBridgeModule_0","tracerv_ctrl"},{"ClockBridgeModule_0","clockBridge_ctrl"},{"ResetPulseBridgeModule_0","resetBridge_ctrl"},{"UARTBridgeModule_0","uartBridge_ctrl"},{"PeekPokeBridgeModule_0","peekPokeBridge_ctrl"}};
  for(auto attr:printBindings){auto row=cast<DictionaryAttr>(attr);auto name=row.getAs<StringAttr>("widgetName"),port=row.getAs<StringAttr>("controlPort");check(name&&port,"real Print identity incomplete");selected.push_back({name.getValue().str(),port.getValue().str()});}
  auto local=[](Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;};
  std::map<std::string,std::string> originals;for(auto module:c.getOps<FModuleOp>())originals[module.getName().str()]=local(module);
  unsigned originalModules=originals.size();
  auto originalAnnotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");
  FModuleOp wrapper;goldengate::FPGAManagedControlRoutingOptions options;options.wrapperName="ProductionControlWrapper";options.masterPort="control";options.allowUnbound=true;
  check(succeeded(goldengate::attachFPGAManagedControlRouter(c,router,selected,options,wrapper,error)),error);progress("routed-seven-real-banks");
  check(succeeded(goldengate::validateFPGAManagedControlRouting(c,wrapper,false,error)),error);
  auto before=local(c);check(failed(goldengate::validateFPGAManagedControlRouting(c,wrapper,true,error))&&!error.empty()&&local(c)==before,"incomplete real boundary must not authorize complete drivers");
  for(auto module:c.getOps<FModuleOp>())if(auto it=originals.find(module.getName().str());it!=originals.end()){check(it->second==local(module),"real original module modified "+module.getName().str());originals.erase(it);}check(originals.empty(),"real original module omitted");
  auto changedAnnotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");check(originalAnnotations.size()==changedAnnotations.size(),"real annotation count changed");
  unsigned constructors=0;
  for(unsigned i=0;i<originalAnnotations.size();++i){auto old=dyn_cast<DictionaryAttr>(originalAnnotations[i]),changed=dyn_cast<DictionaryAttr>(changedAnnotations[i]);if(!old||old.getAs<StringAttr>("class")!=goldengate::AnnotationClasses::BridgeIO)continue;check(bool(changed),"real BridgeIO disappeared");
    for(auto name:{"widgetClass","widgetConstructorKey","clockInfo","channelMapping"})check(old.get(name)==changed.get(name),"real constructor/clock/channel identity changed");++constructors;
  }
  SmallVector<goldengate::ControlMMIOWidget> afterWidgets;SmallVector<goldengate::ControlMMIORegion> afterRegions;
  check(succeeded(goldengate::allocateFPGAManagedControlMMIORegions(c,engine,25,afterWidgets,afterRegions,error)),error);check(afterRegions.size()==regions.size(),"real allocated region count changed");for(unsigned i=0;i<regions.size();++i)check(afterRegions[i].name==regions[i].name&&afterRegions[i].start==regions[i].start&&afterRegions[i].size==regions[i].size,"real allocation changed after routing");
  // The remaining complete slave bundles are explicit intermediate
  // ports. No bank was silently omitted, tied off or declared fully bound.
  unsigned unbound=0;for(auto port:wrapper.getPorts())unbound+=port.name.getValue().starts_with(options.unboundPrefix);
  check(unbound==regions.size()-selected.size(),"real unbound lane count differs");
  auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> output(raw.begin(),raw.end());output.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::OutputFile)),b.getNamedAttr("fileSuffix",b.getStringAttr(".const.h")),b.getNamedAttr("body",b.getStringAttr(""))}));c->setAttr("rawAnnotations",b.getArrayAttr(output));
  std::string header;for(auto region:regions)if(region.name=="FPGAManagedStreamEngine_0")check(succeeded(goldengate::prepareFPGAManagedStreamHeader(c,engine,region,0,header,error)),error);save(prefix+".engine.const.h",header);
  llvm::json::Object proof{{"passed",true},{"originalModulesPreserved",originalModules},{"constructorsPreserved",constructors},{"boundWidgets",selected.size()},{"unboundWidgets",unbound},{"globalRegions",regions.size()},{"completeDriverEmissionRejected",true}};std::string text;llvm::raw_string_ostream out(text);out<<llvm::formatv("{0:2}",llvm::json::Value(std::move(proof)));out.flush();save(prefix+".json",text);
  check(succeeded(verify(*root)),"real routed production IR failed verification");save(prefix+".mlir",local(*root));progress("complete");return 0;
}
