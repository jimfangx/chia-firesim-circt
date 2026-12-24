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
  check(succeeded(goldengate::attachTracerVTokenEngine(c,c.getName(),error)),error);
  progress("raw-producers");
  FModuleOp engine;goldengate::FPGAManagedBridgeOptions opts;opts.controlAddressBits=25;opts.controlIDBits=12;
  check(succeeded(goldengate::mapFPGAManagedBridgeSources(c,opts,engine,error)),error);
  progress("mapped");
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
  // Failure must preserve both caller-owned outputs and the complete IR.
  unsigned negatives=0;llvm::json::Array failures;
  auto reject=[&](StringRef label,unsigned bits){
    SmallVector<goldengate::ControlMMIOWidget> ws{{"sentinel",123}};
    SmallVector<goldengate::ControlMMIORegion> rs{{"sentinel",7,9}};
    std::string before;llvm::raw_string_ostream os(before);c->print(os,OpPrintingFlags().useLocalScope().assumeVerified());os.flush();
    error.clear();check(failed(goldengate::allocateFPGAManagedControlMMIORegions(c,engine,bits,ws,rs,error)),label.str()+" accepted");
    check(!error.empty(),label.str()+" has no diagnostic");
    check(ws.size()==1&&ws[0].name=="sentinel"&&ws[0].registerCount==123&&rs.size()==1&&rs[0].name=="sentinel"&&rs[0].start==7&&rs[0].size==9,label.str()+" changed outputs");
    std::string after;llvm::raw_string_ostream out(after);c->print(out,OpPrintingFlags().useLocalScope().assumeVerified());out.flush();check(before==after,label.str()+" changed circuit");
    failures.push_back(llvm::json::Object{{"case",label},{"diagnostic",error}});++negatives;
  };
  reject("control-width-mismatch",24);
  FModuleOp bank;for(auto m:c.getOps<FModuleOp>())if(m.getName()=="GGSimulationMasterBank")bank=m;
  check(bool(bank),"missing imported SimulationMaster bank");
  auto old=bank->getAttr("goldengate.mmioRegisters");bank->removeAttr("goldengate.mmioRegisters");reject("missing-register-registry",25);bank->setAttr("goldengate.mmioRegisters",old);
  auto marker=engine->getAttr("goldengate.fpgaManagedStreamEngine");NamedAttrList altered(cast<DictionaryAttr>(marker));altered.set("controlAddressBits",b.getI64IntegerAttr(24));engine->setAttr("goldengate.fpgaManagedStreamEngine",altered.getDictionary(&ctx));reject("engine-metadata-differs-from-hardware",25);engine->setAttr("goldengate.fpgaManagedStreamEngine",marker);
  bank->setAttr("goldengate.fpgaManagedStreamEngine",marker);reject("extra-engine",25);bank->removeAttr("goldengate.fpgaManagedStreamEngine");
  progress("atomic-negatives");
  // This selected producer snapshot precedes all final output-header stages.
  // Supply only an empty collateral destination; all emitted values must come
  // from the validated live hardware and the actual global allocation above.
  auto annotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");
  SmallVector<Attribute> outputAnnotations(annotations.begin(),annotations.end());
  for(auto a:annotations){auto d=dyn_cast<DictionaryAttr>(a);auto suffix=d?d.getAs<StringAttr>("fileSuffix"):StringAttr{};check(!suffix||suffix.getValue()!=".const.h","unexpected preexisting output header");}
  outputAnnotations.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::OutputFile)),b.getNamedAttr("fileSuffix",b.getStringAttr(".const.h")),b.getNamedAttr("body",b.getStringAttr(""))}));
  c->setAttr("rawAnnotations",b.getArrayAttr(outputAnnotations));
  std::string header;auto it=llvm::find_if(regions,[](auto r){return r.name=="FPGAManagedStreamEngine_0";});check(it!=regions.end(),"engine has no allocated region");
  check(succeeded(goldengate::prepareFPGAManagedStreamHeader(c,engine,*it,0,header,error)),error);
  save(prefix+".engine.const.h",header);
  llvm::json::Object proof{{"passed",true},{"widgets",std::move(catalog)},{"regions",std::move(map)},{"printSources",hosts.size()},{"sources",parameters.sources.size()},{"atomicNegatives",negatives},{"failures",std::move(failures)}};
  std::string json;llvm::raw_string_ostream jout(json);jout<<llvm::formatv("{0:2}",llvm::json::Value(std::move(proof)));jout.flush();save(prefix+".json",json);
  check(succeeded(verify(*root)),"output IR verification failed");progress("complete");return 0;
}
