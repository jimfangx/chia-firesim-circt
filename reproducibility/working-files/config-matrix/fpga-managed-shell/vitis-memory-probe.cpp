#include "goldengate/FASEDAddressTranslation.h"
#include "goldengate/FASEDHostMemory.h"
#include "goldengate/FASEDHostMemoryBuffer.h"
#include "goldengate/FASEDReadDeinterleaver.h"
#include "goldengate/HostMemoryOutputBuffer.h"
#include "goldengate/HostMemoryPort.h"
#include "goldengate/HostMemoryReadArbiter.h"
#include "goldengate/HostMemoryReadResponses.h"
#include "goldengate/HostMemoryWriteArbiter.h"
#include "goldengate/HostMemoryWriteResponses.h"
#include "goldengate/FPGAManagedWidgetHeaders.h"
#include "goldengate/FPGAManagedControlRouting.h"
#include "goldengate/FPGAManagedPrintHeader.h"
#include "goldengate/FPGAManagedTracerVHeader.h"
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include <chrono>
#include <map>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool ok,const std::string &error){if(!ok)throw std::runtime_error(error);}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static void save(StringRef path,StringRef text){std::error_code ec;llvm::raw_fd_ostream out(path,ec);check(!ec,ec.message());out<<text;}
int main(int argc,char **argv){try{if(argc!=3)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"cannot parse complete-bank input");auto c=*root->getOps<CircuitOp>().begin();std::string error,prefix=argv[2];auto start=std::chrono::steady_clock::now();
 auto step=[&](StringRef name,LogicalResult result){check(succeeded(result),name.str()+": "+error);check(succeeded(verify(*root)),name.str()+": invalid resulting FIRRTL");llvm::outs()<<name<<" seconds="<<std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count()<<'\n';llvm::outs().flush();};
 std::map<std::string,std::string> original;for(auto m:c.getOps<FModuleOp>())original[m.getName().str()]=dump(m);auto originalAnnotations=c->getAttrOfType<ArrayAttr>("rawAnnotations");
 step("attachFASEDHostMemory",goldengate::attachFASEDHostMemory(c,c.getName(),error));
 step("addFASEDAddressTranslation",goldengate::addFASEDAddressTranslation(c,error));
 step("addFASEDReadDeinterleaver",goldengate::addFASEDReadDeinterleaver(c,error));
 step("addFASEDHostMemoryBuffer",goldengate::addFASEDHostMemoryBuffer(c,error));
 step("addHostMemoryWriteArbiter",goldengate::addHostMemoryWriteArbiter(c,error));
 step("routeHostMemoryWriteResponses",goldengate::routeHostMemoryWriteResponses(c,error));
 step("addHostMemoryReadArbiter",goldengate::addHostMemoryReadArbiter(c,error));
 step("routeHostMemoryReadResponses",goldengate::routeHostMemoryReadResponses(c,error));
 step("addHostMemoryOutputBuffer",goldengate::addHostMemoryOutputBuffer(c,error));
 step("specializeHostMemoryPort",goldengate::specializeHostMemoryPort(c,error));

 FModuleOp control,engine;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedControlRouting"))control=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;}
 step("validate-nested-complete-control",goldengate::validateFPGAManagedControlRouting(c,control,true,error));
 unsigned unchanged=0;for(auto m:c.getOps<FModuleOp>())if(original.count(m.getName().str())){check(original[m.getName().str()]==dump(m),"memory assembly changed original module "+m.getName().str());++unchanged;}
 check(unchanged==original.size(),"memory assembly omitted an original module");
 auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");check(raw.size()==originalAnnotations.size(),"memory assembly changed annotation count");unsigned constructors=0;
 for(unsigned i=0;i<raw.size();++i){auto old=dyn_cast<DictionaryAttr>(originalAnnotations[i]),next=dyn_cast<DictionaryAttr>(raw[i]);if(old&&old.getAs<StringAttr>("class")==goldengate::AnnotationClasses::BridgeIO){for(auto name:{"widgetClass","widgetConstructorKey","clockInfo","channelMapping"})check(old.get(name)==next.get(name),"memory mapping changed source constructor/clock/channel literals");++constructors;}}
 using Kind=goldengate::FPGAManagedWidgetHeaderKind;std::string header="sentinel";auto before=dump(*root);step("validate-nine-driver-fragments",goldengate::prepareFPGAManagedWidgetHeaders(c,control,engine,{Kind::SimulationMaster,Kind::ClockBridge,Kind::ResetPulse,Kind::UART,Kind::PeekPoke,Kind::BlockDev,Kind::LoadMem,Kind::TSI,Kind::FASED},header,error));check(before==dump(*root),"nested driver validation mutated IR");save(prefix+".drivers.h",header);
 save(prefix+".mlir",dump(*root));llvm::json::Object proof{{"passed",true},{"originalModulesPreserved",unchanged},{"constructorsPreserved",constructors},{"controlBindingComplete",true},{"platformShellComplete",false}};save(prefix+".json",llvm::formatv("{0:2}",llvm::json::Value(std::move(proof))).str());return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
