#include "goldengate/FPGAManagedTopShell.h"
#include "goldengate/MetasimInterfaceHeader.h"
#include "goldengate/FPGAManagedWidgetHeaders.h"
#include "goldengate/FPGAManagedPrintHeader.h"
#include "goldengate/FPGAManagedTracerVHeader.h"
#include "goldengate/FPGAManagedStreamEngine.h"
#include "goldengate/FPGAManagedControl.h"
#include <filesystem>
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include "llvm/ADT/APSInt.h"
#include <map>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool v,const std::string &s){if(!v)throw std::runtime_error(s);}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static void save(StringRef p,StringRef s){std::error_code ec;llvm::raw_fd_ostream out(p,ec);check(!ec,ec.message());out<<s;}
static FModuleOp named(CircuitOp c,StringRef n){for(auto m:c.getOps<FModuleOp>())if(m.getName()==n)return m;return {};}
static std::pair<FModuleOp,FModuleOp> owners(CircuitOp c){FModuleOp control,engine;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedControlRouting"))control=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;}return {control,engine};}
static unsigned port(FModuleOp m,StringRef n){for(auto [i,p]:llvm::enumerate(m.getPorts()))if(p.name==n)return i;throw std::runtime_error("missing port: "+n.str());}
using Headers=goldengate::MetasimInterfaceHeaders;
static bool same(const Headers &a,const Headers &b){return a.driver==b.driver&&a.verilog==b.verilog&&a.partition==b.partition;}
static std::string engineHeader(CircuitOp c,FModuleOp engine,std::string &error) {
 OwningOpRef<CircuitOp> staged(cast<CircuitOp>(c->clone()));auto raw=(*staged)->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());OpBuilder b(c.getContext());
 for(auto &attr:rows)if(auto row=dyn_cast<DictionaryAttr>(attr))if(row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&row.getAs<StringAttr>("fileSuffix")==".const.h"){NamedAttrList output(row);output.set("body",b.getStringAttr(""));output.erase("goldengate.fpgaManagedStreamHeader");attr=output.getDictionary(c.getContext());}
 (*staged)->setAttr("rawAnnotations",b.getArrayAttr(rows));FModuleOp copied;for(auto m:staged->getOps<FModuleOp>())if(m.getName()==engine.getName())copied=m;
 goldengate::FPGAManagedStreamEngineParameters p;check(succeeded(goldengate::validateFPGAManagedStreamEngineBinding(*staged,copied,p,error)),error);
 SmallVector<goldengate::ControlMMIOWidget> widgets;SmallVector<goldengate::ControlMMIORegion> regions;check(succeeded(goldengate::allocateFPGAManagedControlMMIORegions(*staged,copied,p.controlAddressBits,widgets,regions,error)),error);
 std::string text;unsigned found=0;for(auto region:regions)if(region.name=="FPGAManagedStreamEngine_0"){++found;check(succeeded(goldengate::prepareFPGAManagedStreamHeader(*staged,copied,region,0,text,error)),error);}check(found==1,"missing real allocated engine region");return text;
}
int main(int argc,char **argv){try{
 if(argc!=4)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"invalid input");auto input=*root->getOps<CircuitOp>().begin();std::string error,prefix=argv[2];unsigned address=std::stoul(argv[3]),id=address==12?1:12;check(address==12||address==25,"unexpected test geometry");unsigned positives=0,negatives=0;OpBuilder b(&ctx);std::string target="Fpga\"\\\nTarget";
 for(unsigned channels:{1u,2u,4u}) {
  OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto [control,engine]=owners(c);c->setAttr("goldengate.hostMemoryChannels",b.getI32IntegerAttr(channels));c->setAttr("goldengate.hostMemoryConnectedChannels",b.getI32IntegerAttr(1));auto before=dump(c);
  Headers headers{"old-driver","old-verilog","old-partition"};check(succeeded(goldengate::prepareFPGAManagedMetasimInterfaceHeaders(c,c.getName(),control,engine,target,headers,error)),error);
  check(dump(c)==before,"interface header changed source IR");
  check(StringRef(headers.driver).contains(".ctrl = AXI4Config{"+std::to_string(id)+", "+std::to_string(address)+", 32}")&&StringRef(headers.driver).contains(".cpu_managed = std::nullopt")&&StringRef(headers.driver).contains(".fpga_managed = AXI4Config{4, 22, 512}")&&StringRef(headers.driver).contains(".mem = AXI4Config{16, 34, 64}")&&StringRef(headers.driver).contains(".mem_num_channels = "+std::to_string(channels)),"runtime config differs from actual ports");
  check(StringRef(headers.verilog).contains("`define FPGA_MANAGED_AXI4_PRESENT 1\n")&&StringRef(headers.verilog).contains("`define FPGA_MANAGED_AXI4_ADDR_BITS 22\n")&&!StringRef(headers.verilog).contains("CPU_MANAGED_AXI4_PRESENT")&&!StringRef(headers.verilog).contains("MEM_HAS_CHANNEL-1"),"incorrect endpoint macros");
  for(unsigned i=0;i<channels;++i)check(StringRef(headers.verilog).contains("`define MEM_HAS_CHANNEL"+std::to_string(i)+" 1\n"),"missing physical channel macro");
  using Kind=goldengate::FPGAManagedWidgetHeaderKind;std::string widgets,print,decoder,trace;
  check(succeeded(goldengate::prepareFPGAManagedWidgetHeaders(c,control,engine,{Kind::SimulationMaster,Kind::ClockBridge,Kind::ResetPulse,Kind::UART,Kind::PeekPoke,Kind::BlockDev,Kind::LoadMem,Kind::TSI,Kind::FASED},widgets,error)),error);
  SmallVector<FModuleOp> hosts;auto printOwner=named(c,"GGPrintBridgeHostWrapper");for(auto attr:printOwner->getAttrOfType<ArrayAttr>("goldengate.printHostBindings")){auto row=cast<DictionaryAttr>(attr);hosts.push_back(named(c,row.getAs<StringAttr>("hostModule").getValue()));}
  check(succeeded(goldengate::prepareFPGAManagedPrintHeaders(c,control,engine,hosts,print,decoder,error)),error);check(succeeded(goldengate::prepareFPGAManagedTracerVHeader(c,control,engine,trace,error)),error);
  auto stream=engineHeader(c,engine,error);check(dump(c)==before,"driver/header composition changed source IR");auto dir=prefix+"-"+std::to_string(channels);std::filesystem::create_directories(dir);
  save(dir+"/interface.const.h",headers.driver);save(dir+"/interface.const.vh",headers.verilog);save(dir+"/interface.partition.const.h",headers.partition);save(dir+"/engine.const.h",stream);save(dir+"/widgets.const.h",widgets);save(dir+"/print.const.h",print);save(dir+"/trace.const.h",trace);save(dir+"/print-bridge-decoders.h",decoder);save(dir+"/drivers.all.h",headers.driver+stream+widgets+print+trace);
  llvm::json::Object row{{"controlAddressBits",address},{"controlIDBits",id},{"memoryAddressBits",34},{"memoryIDBits",16},{"memoryDataBits",64},{"memoryChannels",channels},{"fpgaAddressBits",22},{"fpgaIDBits",4},{"fpgaDataBits",512},{"target",target}};save(dir+"/expected.json",llvm::formatv("{0:2}",llvm::json::Value(std::move(row))).str());
  ++positives;llvm::outs()<<"PASS read-only FPGA interface and twelve driver kinds: control="<<address<<"/"<<id<<", physical memory channels="<<channels<<"\n";llvm::outs().flush();
 }
 auto reject=[&](CircuitOp c,StringRef name,StringRef label,StringRef requestedTarget=StringRef("Target")){auto [control,engine]=owners(c);auto before=dump(c);Headers result{"driver-sentinel","verilog-sentinel","partition-sentinel"},original=result;error.clear();check(failed(goldengate::prepareFPGAManagedMetasimInterfaceHeaders(c,name,control,engine,requestedTarget,result,error))&&!error.empty()&&same(result,original)&&dump(c)==before,"header rejection not atomic: "+label.str());++negatives;llvm::outs()<<"PASS reject "<<label<<": "<<error<<'\n';llvm::outs().flush();};
 reject(input,"","empty-boundary");reject(input,"wrong","wrong-boundary");reject(input,input.getName(),"empty-target","");std::string nul("bad\0suffix",10);reject(input,input.getName(),"NUL-target",nul);
 {OwningOpRef<CircuitOp> foreign(cast<CircuitOp>(input->clone()));auto [control,engine]=owners(*foreign);auto before=dump(input);Headers result{"driver","verilog","partition"},original=result;error.clear();check(failed(goldengate::prepareFPGAManagedMetasimInterfaceHeaders(input,input.getName(),control,engine,"Target",result,error))&&!error.empty()&&same(result,original)&&dump(input)==before,"foreign owners accepted");++negatives;}
 {auto before=dump(input);error.clear();check(failed(goldengate::prepareMetasimInterfaceHeader(input,"Target",error))&&!error.empty()&&dump(input)==before,"legacy header phase contract changed");++negatives;}
 for(unsigned mode=0;mode<13;++mode){OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto top=named(c,c.getName());bool changed=false;b.setInsertionPointToEnd(top.getBodyBlock());
  if(mode==0){Value dest=top.getArgument(port(top,"fpga_managed"));for(StringRef field:{"aw","valid"})dest=b.create<SubfieldOp>(top.getLoc(),dest,field);b.create<StrictConnectOp>(top.getLoc(),dest,b.create<ConstantOp>(top.getLoc(),UIntType::get(&ctx,1),APInt(1,0)));changed=true;}
  if(mode==1){FModuleOp fabric;for(auto m:c.getOps<FModuleOp>())if(m->hasAttr("goldengate.fpgaManagedFabric"))fabric=m;for(auto reg:fabric.getOps<RegResetOp>()){auto value=reg.getResetValue().getDefiningOp<ConstantOp>();if(!value)continue;auto type=cast<UIntType>(reg.getResult().getType());b.setInsertionPoint(reg);reg->setOperand(2,b.create<ConstantOp>(reg.getLoc(),type,value.getValue()^APInt(*type.getWidth(),1)));changed=true;break;}}
  if(mode==2){FModuleOp fabric;for(auto m:c.getOps<FModuleOp>())if(m->hasAttr("goldengate.fpgaManagedFabric"))fabric=m;b.create<InstanceOp>(top.getLoc(),fabric,"duplicateFabric");changed=true;}
  if(mode==3){top.insertPorts({{top.getNumPorts(),PortInfo(b.getStringAttr("unhandledInput"),UIntType::get(&ctx,1),Direction::In)}});changed=true;}
  if(mode==4){top.insertPorts({{top.getNumPorts(),PortInfo(b.getStringAttr("unhandledClock"),ClockType::get(&ctx),Direction::Out)}});changed=true;}
  if(mode==5){c->setAttr("goldengate.hostMemoryEnabled",b.getBoolAttr(false));changed=true;}
  if(mode==6||mode==7){auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());for(auto &attr:rows)if(auto row=dyn_cast<DictionaryAttr>(attr))if(row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::HostClock){NamedAttrList n(row);if(mode==6)n.set("target",b.getStringAttr("~wrong|wrong>hostClock"));else n.set("class",b.getStringAttr("test.RemovedClockIdentity"));attr=n.getDictionary(&ctx);changed=true;break;}c->setAttr("rawAnnotations",b.getArrayAttr(rows));}
  if(mode==8){auto [control,engine]=owners(c);b.create<InstanceOp>(top.getLoc(),engine,"duplicateEngine");changed=true;}
  if(mode==9){b.setInsertionPointToEnd(c.getBodyBlock());b.create<FModuleOp>(c.getLoc(),b.getStringAttr("FPGATop"),ConventionAttr::get(&ctx,Convention::Internal),ArrayRef<PortInfo>{});changed=true;}
  if(mode==10){b.setInsertionPointToEnd(c.getBodyBlock());b.create<FExtModuleOp>(c.getLoc(),b.getStringAttr("FPGATop"),ConventionAttr::get(&ctx,Convention::Internal),ArrayRef<PortInfo>{},"ExistingExternalTop");changed=true;}
  if(mode==11){c->setAttr("goldengate.hostMemoryIDBits",b.getI32IntegerAttr(17));changed=true;}
  if(mode==12){auto adapter=named(c,"GGHostMemoryPortAdapter");for(auto wire:adapter.getOps<StrictConnectOp>())if(auto type=dyn_cast<UIntType>(wire.getSrc().getType());type&&type.getWidth()&&!wire.getSrc().getDefiningOp<ConstantOp>()){b.setInsertionPoint(wire);wire->setOperand(1,b.create<ConstantOp>(wire.getLoc(),type,APInt(*type.getWidth(),0)));changed=true;break;}}
  check(changed&&succeeded(verify(c)),"shell negative must mutate valid FIRRTL");reject(c,c.getName(),"mutation-"+std::to_string(mode));
 }
 llvm::json::Object proof{{"passed",true},{"interfaceCases",positives},{"atomicNegatives",negatives},{"runtimeWidgetKinds",12},{"fullPlatformComplete",false}};save(prefix+".json",llvm::formatv("{0:2}",llvm::json::Value(std::move(proof))).str());return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
