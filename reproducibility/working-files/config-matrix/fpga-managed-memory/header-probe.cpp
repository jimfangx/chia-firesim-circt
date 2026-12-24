#include "goldengate/FPGAManagedWidgetHeaders.h"
#include "goldengate/SimulationMasterHeader.h"
#include "goldengate/ClockBridgeHeader.h"
#include "goldengate/ResetPulseHeader.h"
#include "goldengate/UARTHeader.h"
#include "goldengate/PeekPokeHeader.h"
#include "goldengate/BlockDevHeader.h"
#include "goldengate/LoadMemHeader.h"
#include "goldengate/TSIHeader.h"
#include "goldengate/FASEDHeader.h"
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include <functional>
#include <fstream>
#include <regex>
#include <map>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;using Kind=goldengate::FPGAManagedWidgetHeaderKind;
static void check(bool ok,const std::string &message){if(!ok)throw std::runtime_error(message);}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static void save(StringRef path,StringRef text){std::error_code ec;llvm::raw_fd_ostream out(path,ec);check(!ec,ec.message());out<<text;}
static FModuleOp named(CircuitOp c,StringRef name){for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)return m;return {};}
static std::pair<FModuleOp,FModuleOp> owners(CircuitOp c){FModuleOp engine,wrapper;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;if(m->hasAttr("goldengate.fpgaManagedControlRouting"))wrapper=m;}return {wrapper,engine};}
static std::string body(CircuitOp c){for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations")){auto row=dyn_cast<DictionaryAttr>(attr);if(row&&row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&row.getAs<StringAttr>("fileSuffix")==".const.h")return row.getAs<StringAttr>("body").getValue().str();}throw std::runtime_error("header missing");}
static void clearHeader(CircuitOp c){OpBuilder b(c.getContext());auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());bool found=false;for(auto &attr:rows)if(auto row=dyn_cast<DictionaryAttr>(attr))if(row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&row.getAs<StringAttr>("fileSuffix")==".const.h"){found=true;NamedAttrList n(row);for(auto item:row)if(item.getName().getValue().starts_with("goldengate."))n.erase(item.getName());n.set("body",b.getStringAttr(""));attr=n.getDictionary(c.getContext());}if(!found)rows.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::OutputFile)),b.getNamedAttr("fileSuffix",b.getStringAttr(".const.h")),b.getNamedAttr("body",b.getStringAttr(""))}));c->setAttr("rawAnnotations",b.getArrayAttr(rows));}
int main(int argc,char **argv){try{
 if(argc!=7)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx),reference=parseSourceFile<ModuleOp>(argv[2],&ctx),partial=parseSourceFile<ModuleOp>(argv[3],&ctx);auto controlOnly=parseSourceFile<ModuleOp>(argv[6],&ctx);check(root&&reference&&partial&&controlOnly,"invalid input");auto c=*root->getOps<CircuitOp>().begin(),ref=*reference->getOps<CircuitOp>().begin();auto [wrapper,engine]=owners(c);std::string prefix=argv[4],error;
 struct Case{Kind kind;const char *label;const char *widget;LogicalResult(*legacy)(CircuitOp,std::string&);};
 SmallVector<Case> cases{{Kind::SimulationMaster,"master","SimulationMaster_0",goldengate::prepareSimulationMasterHeader},{Kind::ClockBridge,"clock","ClockBridgeModule_0",goldengate::prepareClockBridgeHeader},{Kind::ResetPulse,"reset","ResetPulseBridgeModule_0",goldengate::prepareResetPulseHeader},{Kind::UART,"uart","UARTBridgeModule_0",goldengate::prepareUARTHeader},{Kind::PeekPoke,"peek","PeekPokeBridgeModule_0",goldengate::preparePeekPokeHeader},{Kind::BlockDev,"blockdev","BlockDevBridgeModule_0",goldengate::prepareBlockDevHeader},{Kind::LoadMem,"loadmem","LoadMemWidget_0",goldengate::prepareLoadMemHeader},{Kind::TSI,"tsi","TSIBridgeModule_0",goldengate::prepareTSIHeader},{Kind::FASED,"fased","FASEDMemoryTimingModel_0",goldengate::prepareFASEDHeader}};
 std::map<std::string,std::pair<uint64_t,uint64_t>> allocation;
 std::ifstream rows(argv[5]);std::string name;uint64_t base,size;while(rows>>name>>base>>size)allocation[name]={base,size};
 check(allocation.size()==12,"source-validated FPGA allocation fixture missing");
 auto relocate=[&](std::string text,StringRef widget){
  auto decoder=named(ref,"GGControlAddressDecode");auto rows=decoder->getAttrOfType<ArrayAttr>("goldengate.controlRegions");
  uint64_t oldBase=0,oldSize=0;bool found=false;for(auto attr:rows){auto row=cast<DictionaryAttr>(attr);if(row.getAs<StringAttr>("name")==widget){oldBase=row.getAs<IntegerAttr>("start").getInt();oldSize=row.getAs<IntegerAttr>("size").getInt();found=true;}}
  check(found&&allocation.count(widget.str()),"missing independent old/new allocation");auto [nextBase,nextSize]=allocation[widget.str()];check(oldSize==nextSize,"bank allocation size changed");
  std::regex address(R"((\.[A-Za-z_][A-Za-z_0-9]*\s*=\s*)([0-9]+))");std::string result;size_t offset=0;
  for(std::sregex_iterator it(text.begin(),text.end(),address),end;it!=end;++it){auto m=*it;auto value=std::stoull(m[2].str());result+=text.substr(offset,m.position()-offset);result+=m[1].str();result+=std::to_string(value>=oldBase&&value<oldBase+oldSize?value-oldBase+nextBase:value);offset=m.position()+m.length();}
  result+=text.substr(offset);return result;
 };
 auto before=dump(*root);SmallVector<Kind> selection;std::string expectedCombined;
 std::string loadMemText;
 for(auto test:cases){
  OwningOpRef<CircuitOp> old(cast<CircuitOp>(ref->clone()));clearHeader(*old);size_t skip=0;
  if(test.kind==Kind::TSI){check(succeeded(goldengate::prepareLoadMemHeader(*old,error)),"legacy TSI LoadMem dependency: "+error);skip=body(*old).size();}
  auto result=test.legacy(*old,error);check(succeeded(result),std::string(test.label)+" legacy header: "+error);
  auto expected=relocate(body(*old).substr(skip),test.widget);std::string actual="sentinel";
  SmallVector<Kind> chosen;if(test.kind==Kind::TSI)chosen.push_back(Kind::LoadMem);chosen.push_back(test.kind);
  result=goldengate::prepareFPGAManagedWidgetHeaders(c,wrapper,engine,chosen,actual,error);
  check(succeeded(result),std::string(test.label)+" allocated header: "+error);
  if(test.kind==Kind::TSI){check(StringRef(actual).starts_with(loadMemText),"TSI dependency changed LoadMem fragment");actual.erase(0,loadMemText.size());}
  check(actual==expected,std::string(test.label)+" differs from frozen compiler header");
  if(test.kind==Kind::LoadMem)loadMemText=actual;
  check(before==dump(*root),"driver validation mutated original");save(prefix+"."+test.label+".h",actual);
  selection.push_back(test.kind);expectedCombined+=expected;
  llvm::outs()<<"PASS allocated "<<test.label<<" preserves legacy ABI with source-validated FPGA addresses\n";llvm::outs().flush();
 }
 std::string combined;auto result=goldengate::prepareFPGAManagedWidgetHeaders(c,wrapper,engine,selection,combined,error);check(succeeded(result)&&combined==expectedCombined&&before==dump(*root),"combined headers changed output/IR: "+error);save(prefix+".combined.h",combined);
 unsigned negatives=0;auto reject=[&](CircuitOp bad,ArrayRef<Kind> chosen,StringRef label){auto [w,e]=owners(bad);auto original=dump(bad);std::string text="unchanged";error.clear();auto result=goldengate::prepareFPGAManagedWidgetHeaders(bad,w,e,chosen,text,error);check(failed(result)&&!error.empty()&&text=="unchanged"&&dump(bad)==original,label.str()+" did not reject atomically");++negatives;llvm::outs()<<"PASS reject "<<label<<": "<<error<<'\n';llvm::outs().flush();};
 reject(*controlOnly->getOps<CircuitOp>().begin(),{Kind::LoadMem},"LoadMem-platform-interface-pending");check(error.find("live platform interface")!=std::string::npos,"LoadMem must reach the real platform-interface dependency: "+error);
 {OwningOpRef<CircuitOp> malformed(cast<CircuitOp>(c->clone()));auto raw=(*malformed)->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());for(auto &attr:rows)if(auto row=dyn_cast<DictionaryAttr>(attr))if(row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile){NamedAttrList n(row);n.erase("fileSuffix");attr=n.getDictionary(&ctx);break;}OpBuilder b(&ctx);(*malformed)->setAttr("rawAnnotations",b.getArrayAttr(rows));reject(*malformed,{Kind::ClockBridge},"malformed-output");}
 reject(c,{},"empty-selection");reject(c,{Kind::ClockBridge,Kind::ClockBridge},"duplicate-selection");reject(c,{static_cast<Kind>(99)},"unknown-selection");reject(*partial->getOps<CircuitOp>().begin(),{Kind::ClockBridge},"incomplete-control-graph");
 for(unsigned mutation=0;mutation<7;++mutation){OwningOpRef<CircuitOp> copy(cast<CircuitOp>(c->clone()));auto bank=named(*copy,"GGSingleClockBridge"),adapter=named(*copy,"GGClockBridgeMCRFile");OpBuilder b(&ctx);b.setInsertionPointToEnd(copy->getBodyBlock());
  if(mutation==0){auto rows=bank->getAttrOfType<ArrayAttr>("goldengate.mmioRegisters");SmallVector<Attribute> values(rows.begin(),rows.end());NamedAttrList row(cast<DictionaryAttr>(values[0]));row.set("name",b.getStringAttr("wrong"));values[0]=row.getDictionary(&ctx);bank->setAttr("goldengate.mmioRegisters",b.getArrayAttr(values));}
  if(mutation==1){for(auto reg:adapter.getOps<RegResetOp>())if(reg.getName()=="arFired"){b.setInsertionPoint(reg);auto one=b.create<ConstantOp>(reg.getLoc(),UIntType::get(&ctx,1),APInt(1,1));reg->setOperand(2,one);break;}}
  if(mutation==2||mutation==3){InstanceOp inst;copy->walk([&](InstanceOp i){if(i.getModuleName()==(mutation==2?adapter.getName():bank.getName()))inst=i;});check(bool(inst),"missing mutation instance");b.setInsertionPointAfter(inst);if(mutation==2){auto read=b.create<SubfieldOp>(inst.getLoc(),inst.getResult(3),"read");auto slot=b.create<SubindexOp>(inst.getLoc(),read,0);auto bits=b.create<SubfieldOp>(inst.getLoc(),slot,"bits");auto zero=b.create<ConstantOp>(inst.getLoc(),UIntType::get(&ctx,32),APInt(32,0));b.create<StrictConnectOp>(inst.getLoc(),bits,zero);}else{auto zero=b.create<ConstantOp>(inst.getLoc(),UIntType::get(&ctx,1),APInt(1,0));auto clock=b.create<AsClockPrimOp>(inst.getLoc(),zero);b.create<StrictConnectOp>(inst.getLoc(),inst.getResult(0),clock);}}
  if(mutation==4){auto top=named(*copy,copy->getName());b.setInsertionPointToEnd(top.getBodyBlock());b.create<InstanceOp>(copy->getLoc(),bank,"extraClockBank");}
  if(mutation==5){NamedAttrList key(bank->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor"));key.set("extra",b.getBoolAttr(true));bank->setAttr("goldengate.bridgeConstructor",key.getDictionary(&ctx));}
  if(mutation==6){auto raw=(*copy)->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());for(auto &attr:rows)if(auto row=dyn_cast<DictionaryAttr>(attr))if(auto cls=row.getAs<StringAttr>("widgetClass");cls&&cls.getValue()=="midas.widgets.ClockBridgeModule"){NamedAttrList n(row);n.set("target",b.getStringAttr("~"+copy->getName().str()+"|GGResetPulseBridge>hPort"));attr=n.getDictionary(&ctx);}(*copy)->setAttr("rawAnnotations",b.getArrayAttr(rows));}
  check(succeeded(verify(*copy)),"negative mutation must remain valid FIRRTL");if(mutation==0)reject(*copy,{Kind::SimulationMaster,Kind::ClockBridge},"late-clock-bank-ABI");else reject(*copy,{Kind::ClockBridge},"clock-mutation-"+std::to_string(mutation));}
 reject(c,{Kind::TSI},"TSI-requires-LoadMem-selection");
 reject(c,{Kind::TSI,Kind::LoadMem},"TSI-requires-prior-LoadMem-validation");
 for(unsigned mutation=0;mutation<5;++mutation){
  OwningOpRef<CircuitOp> copy(cast<CircuitOp>(c->clone()));OpBuilder b(&ctx);bool changed=false;
  if(mutation==0){auto adapter=named(*copy,"GGHostMemoryPortAdapter");for(auto wire:adapter.getOps<StrictConnectOp>())if(auto type=dyn_cast<UIntType>(wire.getSrc().getType());type&&type.getWidth()&&!wire.getSrc().getDefiningOp<ConstantOp>()){
    b.setInsertionPoint(wire);auto zero=b.create<ConstantOp>(wire.getLoc(),type,APInt(*type.getWidth(),0));wire->setOperand(1,zero);changed=true;break;
  }}
  if(mutation==1){auto top=named(*copy,"GGHostMemoryPlatformWrapper");unsigned port=0;while(port<top.getNumPorts()&&top.getPortName(port)!="mem_0")++port;check(port<top.getNumPorts(),"memory port missing");
    b.setInsertionPointToEnd(top.getBodyBlock());Value dest=top.getArgument(port);for(StringRef field:{"aw","valid"})dest=b.create<SubfieldOp>(top.getLoc(),dest,field);
    auto zero=b.create<ConstantOp>(top.getLoc(),UIntType::get(&ctx,1),APInt(1,0));b.create<StrictConnectOp>(top.getLoc(),dest,zero);changed=true;
  }
  if(mutation==2){auto predecessor=named(*copy,"GGHostMemoryReadResponseWrapper");for(auto inst:predecessor.getOps<InstanceOp>())if(inst.getName()=="host_memory_buffer"){
    b.setInsertionPointAfter(inst);auto zero=b.create<ConstantOp>(inst.getLoc(),UIntType::get(&ctx,1),APInt(1,0));auto clock=b.create<AsClockPrimOp>(inst.getLoc(),zero);b.create<StrictConnectOp>(inst.getLoc(),inst.getResult(0),clock);changed=true;break;
  }}
  if(mutation==3){auto translation=named(*copy,"GGFASEDAddressTranslation");NamedAttrList region(translation->getAttrOfType<DictionaryAttr>("goldengate.memoryRegion"));auto offset=cast<IntegerAttr>(region.get("offset"));region.set("offset",b.getIntegerAttr(offset.getType(),offset.getInt()+1));translation->setAttr("goldengate.memoryRegion",region.getDictionary(&ctx));changed=true;}
  if(mutation==4){auto translation=named(*copy,"GGFASEDAddressTranslation");b.setInsertionPointToEnd(translation.getBodyBlock());Value dest=translation.getArgument(3);for(StringRef field:{"aw","bits","addr"})dest=b.create<SubfieldOp>(translation.getLoc(),dest,field);auto type=cast<UIntType>(dest.getType());auto zero=b.create<ConstantOp>(translation.getLoc(),type,APInt(*type.getWidth(),0));b.create<StrictConnectOp>(translation.getLoc(),dest,zero);changed=true;}
  check(changed,"memory negative did not mutate its real owner");check(succeeded(verify(*copy)),"memory negative must remain valid FIRRTL");
  if(mutation<3)reject(*copy,{Kind::LoadMem},"memory-boundary-mutation-"+std::to_string(mutation));else reject(*copy,{Kind::LoadMem,Kind::TSI},"memory-translation-mutation-"+std::to_string(mutation));
 }
 llvm::json::Object proof{{"passed",true},{"legacyABIBridgeKinds",cases.size()},{"atomicNegatives",negatives},{"completeDriverRegistry",false}};save(prefix+".json",llvm::formatv("{0:2}",llvm::json::Value(std::move(proof))).str());return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
