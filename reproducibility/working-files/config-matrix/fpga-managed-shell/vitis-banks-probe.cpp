#include "goldengate/BlockDevDataQueue.h"
#include "goldengate/BlockDevMMIOBank.h"
#include "goldengate/BlockDevReadLatency.h"
#include "goldengate/BlockDevReadResponseQueue.h"
#include "goldengate/BlockDevRequestQueue.h"
#include "goldengate/BlockDevResponseScheduler.h"
#include "goldengate/BlockDevTokenEngine.h"
#include "goldengate/BlockDevWriteAckQueue.h"
#include "goldengate/BlockDevWriteLatency.h"
#include "goldengate/ClockBridgeControl.h"
#include "goldengate/FASEDFunctionalModelRegister.h"
#include "goldengate/FASEDHistograms.h"
#include "goldengate/FASEDHostOutstanding.h"
#include "goldengate/FASEDIngressARQueue.h"
#include "goldengate/FASEDIngressAWQueue.h"
#include "goldengate/FASEDIngressCredits.h"
#include "goldengate/FASEDIngressDeadlock.h"
#include "goldengate/FASEDIngressIssue.h"
#include "goldengate/FASEDIngressOrder.h"
#include "goldengate/FASEDIngressWQueue.h"
#include "goldengate/FASEDLatencyRegisters.h"
#include "goldengate/FASEDMMIOBank.h"
#include "goldengate/FASEDReadAdmission.h"
#include "goldengate/FASEDReadBuffer.h"
#include "goldengate/FASEDReadLatency.h"
#include "goldengate/FASEDReadScheduler.h"
#include "goldengate/FASEDRequestLimits.h"
#include "goldengate/FASEDResponseErrors.h"
#include "goldengate/FASEDResponseReleaser.h"
#include "goldengate/FASEDStatistics.h"
#include "goldengate/FASEDTimingAWQueue.h"
#include "goldengate/FASEDTimingCycle.h"
#include "goldengate/FASEDTokenEngine.h"
#include "goldengate/FASEDWriteAdmission.h"
#include "goldengate/FASEDWriteEgress.h"
#include "goldengate/FASEDWriteLatency.h"
#include "goldengate/FASEDWritePairing.h"
#include "goldengate/FASEDWriteRetirement.h"
#include "goldengate/LoadMemWriter.h"
#include "goldengate/SimulationMaster.h"
#include "goldengate/TSIMMIOBank.h"
#include "goldengate/TSITokenEngine.h"
#include "goldengate/TSIWordQueues.h"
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
  c->setAttr("goldengate.platformHasQSFP",b.getBoolAttr(false));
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
  check(succeeded(goldengate::materializeUnbufferedPrintBridgeHosts(c,controls,12,1,hosts,error)),error);
  check(!hosts.empty(),"reference must exercise actual synthesized Print sources");
  check(succeeded(goldengate::bindUnbufferedPrintBridgeHosts(c,hosts,error)),error);
  auto stage=[&](StringRef label,LogicalResult result){check(succeeded(result),label.str()+": "+error);check(succeeded(verify(*root)),label.str()+" invalid FIRRTL");progress(label);};
  stage("clock-producer",goldengate::addClockBridge(c,error));
  stage("clock-control",goldengate::mapClockBridgeControl(c,12,1,error));
  stage("reset-producer",goldengate::addResetPulseBridge(c,error));
  stage("reset-control",goldengate::mapResetPulseBridgeControl(c,12,1,error));
  c->setAttr("goldengate.uartEnabled",b.getBoolAttr(true));c->setAttr("goldengate.tsiEnabled",b.getBoolAttr(true));
  stage("uart-serial",goldengate::addUARTSerialEngine(c,error));
  stage("uart-byte-queues",goldengate::addUARTByteQueues(c,error));
  stage("uart-mmio",goldengate::addUARTMMIOBank(c,error));
  stage("uart-control",goldengate::mapUARTBridgeControl(c,12,1,error));
  stage("peek-poke-cycle",goldengate::addPeekPokeCycleEngine(c,error));
  stage("peek-poke-mmio",goldengate::addPeekPokeMMIOBank(c,error));
  stage("peek-poke-control",goldengate::mapPeekPokeBridgeControl(c,12,1,error));

  check(succeeded(goldengate::attachTracerVTokenEngine(c,c.getName(),error)),error);
  check(succeeded(goldengate::addTracerVTriggerConfig(c,error)),error);
  check(succeeded(goldengate::mapTracerVBridgeControl(c,12,1,error)),error);
  progress("raw-producers");
  FModuleOp engine;goldengate::FPGAManagedBridgeOptions opts;opts.controlAddressBits=12;opts.controlIDBits=1;
  check(succeeded(goldengate::mapFPGAManagedBridgeSources(c,opts,engine,error)),error);
  progress("mapped");
  c->setAttr("goldengate.blockDevEnabled",b.getBoolAttr(true));
  stage("loadmem-writer",goldengate::attachLoadMemWriter(c,c.getName(),error));
  stage("addLoadMemRequests",goldengate::addLoadMemRequests(c,error));
  stage("addLoadMemWriteMMIO",goldengate::addLoadMemWriteMMIO(c,error));
  stage("addLoadMemWriteData",goldengate::addLoadMemWriteData(c,error));
  stage("addLoadMemReadRequests",goldengate::addLoadMemReadRequests(c,error));
  stage("addLoadMemReadData",goldengate::addLoadMemReadData(c,error));
  stage("loadmem-control",goldengate::mapLoadMemControl(c,12,1,error));
  FModuleOp simBank;
  stage("simulation-master-bank",goldengate::materializeSimulationMasterBank(c,simBank,error));
  stage("simulation-master-attach",goldengate::attachSimulationMasterBank(c,simBank,c.getName(),error));
  stage("simulation-master-control",goldengate::mapSimulationMasterControl(c,12,1,error));
  stage("tsi-token",goldengate::attachTSITokenEngine(c,c.getName(),error));
  stage("tsi-word-queues",goldengate::addTSIWordQueues(c,error));
  stage("tsi-mmio",goldengate::addTSIMMIOBank(c,error));
  stage("tsi-control",goldengate::mapTSIBridgeControl(c,12,1,error));
  stage("blockdev-token",goldengate::attachBlockDevTokenEngine(c,c.getName(),error));
  stage("addBlockDevRequestQueue",goldengate::addBlockDevRequestQueue(c,error));
  stage("addBlockDevDataQueue",goldengate::addBlockDevDataQueue(c,error));
  stage("addBlockDevReadResponseQueue",goldengate::addBlockDevReadResponseQueue(c,error));
  stage("addBlockDevWriteAckQueue",goldengate::addBlockDevWriteAckQueue(c,error));
  stage("addBlockDevMMIOBank",goldengate::addBlockDevMMIOBank(c,error));
  stage("blockdev-control",goldengate::mapBlockDevBridgeControl(c,12,1,error));
  stage("blockdev-write-latency",goldengate::attachBlockDevWriteLatency(c,c.getName(),error));
  stage("blockdev-read-latency",goldengate::addBlockDevReadLatency(c,error));
  stage("blockdev-response-scheduler",goldengate::addBlockDevResponseScheduler(c,error));
  stage("fased-token",goldengate::attachFASEDTokenEngine(c,c.getName(),error));
  stage("addFASEDHostOutstanding",goldengate::addFASEDHostOutstanding(c,error));
  stage("addFASEDIngressAWQueue",goldengate::addFASEDIngressAWQueue(c,error));
  stage("addFASEDIngressWQueue",goldengate::addFASEDIngressWQueue(c,error));
  stage("addFASEDIngressARQueue",goldengate::addFASEDIngressARQueue(c,error));
  stage("addFASEDIngressCredits",goldengate::addFASEDIngressCredits(c,error));
  stage("addFASEDIngressOrder",goldengate::addFASEDIngressOrder(c,error));
  stage("addFASEDIngressIssue",goldengate::addFASEDIngressIssue(c,error));
  stage("addFASEDIngressDeadlock",goldengate::addFASEDIngressDeadlock(c,error));
  stage("addFASEDReadBuffer",goldengate::addFASEDReadBuffer(c,error));
  stage("addFASEDReadScheduler",goldengate::addFASEDReadScheduler(c,error));
  stage("addFASEDWriteEgress",goldengate::addFASEDWriteEgress(c,error));
  stage("addFASEDResponseReleaser",goldengate::addFASEDResponseReleaser(c,error));
  stage("addFASEDTimingCycle",goldengate::addFASEDTimingCycle(c,error));
  stage("addFASEDReadLatency",goldengate::addFASEDReadLatency(c,error));
  stage("addFASEDWriteLatency",goldengate::addFASEDWriteLatency(c,error));
  stage("addFASEDTimingAWQueue",goldengate::addFASEDTimingAWQueue(c,error));
  stage("addFASEDWritePairing",goldengate::addFASEDWritePairing(c,error));
  stage("bindFASEDWriteRetirement",goldengate::bindFASEDWriteRetirement(c,error));
  stage("bindFASEDWriteAdmission",goldengate::bindFASEDWriteAdmission(c,error));
  stage("bindFASEDReadAdmission",goldengate::bindFASEDReadAdmission(c,error));
  stage("addFASEDRequestLimits",goldengate::addFASEDRequestLimits(c,error));
  stage("addFASEDLatencyRegisters",goldengate::addFASEDLatencyRegisters(c,error));
  stage("addFASEDFunctionalModelRegister",goldengate::addFASEDFunctionalModelRegister(c,error));
  stage("addFASEDResponseErrors",goldengate::addFASEDResponseErrors(c,error));
  stage("addFASEDStatistics",goldengate::addFASEDStatistics(c,error));
  stage("addFASEDHistograms",goldengate::addFASEDHistograms(c,error));
  stage("addFASEDMMIOBank",goldengate::addFASEDMMIOBank(c,error));
  stage("fased-control",goldengate::mapFASEDBridgeControl(c,12,1,error));
  SmallVector<goldengate::ControlMMIOWidget> widgets;
  SmallVector<goldengate::ControlMMIORegion> regions;
  check(succeeded(goldengate::allocateFPGAManagedControlMMIORegions(c,engine,12,widgets,regions,error)),error);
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
  check(succeeded(goldengate::materializeFPGAManagedControlRouter(c,{"ProductionControlRouter",12,1},regions,router,error)),error);
  auto bound=[&](){for(auto m:c.getOps<FModuleOp>())if(m.getName()=="GGPrintBridgeHostWrapper")return m;return FModuleOp{};}();
  check(bool(bound),"real Print wrapper missing");auto printBindings=bound->getAttrOfType<ArrayAttr>("goldengate.printHostBindings");check(bool(printBindings),"real Print binding catalog missing");
  SmallVector<goldengate::ControlWidgetPort> selected{{"FPGAManagedStreamEngine_0","fpga_stream_ctrl"},{"TracerVBridgeModule_0","tracerv_ctrl"},{"ClockBridgeModule_0","clockBridge_ctrl"},{"ResetPulseBridgeModule_0","resetBridge_ctrl"},{"UARTBridgeModule_0","uartBridge_ctrl"},{"PeekPokeBridgeModule_0","peekPokeBridge_ctrl"}};
  for(auto port:SmallVector<goldengate::ControlWidgetPort>{{"SimulationMaster_0","simulationMaster_ctrl"},{"TSIBridgeModule_0","tsiBridge_ctrl"},{"BlockDevBridgeModule_0","blockdevBridge_ctrl"},{"FASEDMemoryTimingModel_0","fasedBridge_ctrl"},{"LoadMemWidget_0","loadmem_ctrl"}})selected.push_back(port);
  for(auto attr:printBindings){auto row=cast<DictionaryAttr>(attr);auto name=row.getAs<StringAttr>("widgetName"),port=row.getAs<StringAttr>("controlPort");check(name&&port,"real Print identity incomplete");selected.push_back({name.getValue().str(),port.getValue().str()});}
  auto local=[](Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;};
  std::map<std::string,std::string> originals;for(auto module:c.getOps<FModuleOp>())originals[module.getName().str()]=local(module);
  unsigned originalModules=originals.size();
  auto originalAnnotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");
  FModuleOp wrapper;goldengate::FPGAManagedControlRoutingOptions options;options.wrapperName="ProductionControlWrapper";options.masterPort="control";options.allowUnbound=false;
  check(succeeded(goldengate::attachFPGAManagedControlRouter(c,router,selected,options,wrapper,error)),error);progress("routed-twelve-real-banks");
  check(succeeded(goldengate::validateFPGAManagedControlRouting(c,wrapper,true,error)),error);
  for(auto module:c.getOps<FModuleOp>())if(auto it=originals.find(module.getName().str());it!=originals.end()){check(it->second==local(module),"real original module modified "+module.getName().str());originals.erase(it);}check(originals.empty(),"real original module omitted");
  auto changedAnnotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");check(originalAnnotations.size()==changedAnnotations.size(),"real annotation count changed");
  unsigned constructors=0;
  for(unsigned i=0;i<originalAnnotations.size();++i){auto old=dyn_cast<DictionaryAttr>(originalAnnotations[i]),changed=dyn_cast<DictionaryAttr>(changedAnnotations[i]);if(!old||old.getAs<StringAttr>("class")!=goldengate::AnnotationClasses::BridgeIO)continue;check(bool(changed),"real BridgeIO disappeared");
    for(auto name:{"widgetClass","widgetConstructorKey","clockInfo","channelMapping"})check(old.get(name)==changed.get(name),"real constructor/clock/channel identity changed");++constructors;
  }
  SmallVector<goldengate::ControlMMIOWidget> afterWidgets;SmallVector<goldengate::ControlMMIORegion> afterRegions;
  check(succeeded(goldengate::allocateFPGAManagedControlMMIORegions(c,engine,12,afterWidgets,afterRegions,error)),error);check(afterRegions.size()==regions.size(),"real allocated region count changed");for(unsigned i=0;i<regions.size();++i)check(afterRegions[i].name==regions[i].name&&afterRegions[i].start==regions[i].start&&afterRegions[i].size==regions[i].size,"real allocation changed after routing");
  // Every original widget has its actual bank and an active control route.
  unsigned unbound=0;for(auto port:wrapper.getPorts())unbound+=port.name.getValue().starts_with(options.unboundPrefix);
  check(unbound==regions.size()-selected.size(),"real unbound lane count differs");
  auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> output(raw.begin(),raw.end());output.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::OutputFile)),b.getNamedAttr("fileSuffix",b.getStringAttr(".const.h")),b.getNamedAttr("body",b.getStringAttr(""))}));c->setAttr("rawAnnotations",b.getArrayAttr(output));
  std::string header;for(auto region:regions)if(region.name=="FPGAManagedStreamEngine_0")check(succeeded(goldengate::prepareFPGAManagedStreamHeader(c,engine,region,0,header,error)),error);save(prefix+".engine.const.h",header);
  llvm::json::Object proof{{"passed",true},{"originalModulesPreserved",originalModules},{"constructorsPreserved",constructors},{"boundWidgets",selected.size()},{"unboundWidgets",unbound},{"globalRegions",regions.size()},{"completeControlBindingValidated",true}};std::string text;llvm::raw_string_ostream out(text);out<<llvm::formatv("{0:2}",llvm::json::Value(std::move(proof)));out.flush();save(prefix+".json",text);
  check(succeeded(verify(*root)),"real routed production IR failed verification");save(prefix+".mlir",local(*root));progress("complete");return 0;
}
