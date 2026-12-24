#include "goldengate/FPGAManagedDriverHeader.h"
#include "goldengate/FPGAManagedTopShell.h"
#include "goldengate/FPGAManagedControl.h"
#include "goldengate/FPGAManagedStreamEngine.h"
#include "goldengate/AnnotationClasses.h"
#include "goldengate/AnnotationEmission.h"
#include "goldengate/VitisShim.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include "llvm/ADT/APSInt.h"
#include <filesystem>
#include <map>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool v,const std::string &s){if(!v)throw std::runtime_error(s);}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static void save(StringRef path,StringRef s){std::error_code ec;llvm::raw_fd_ostream out(path,ec);check(!ec,ec.message());out<<s;}
static FModuleOp named(CircuitOp c,StringRef name){for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)return m;return {};}
static std::pair<FModuleOp,FModuleOp> owners(CircuitOp c){FModuleOp control,engine;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedControlRouting"))control=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;}return {control,engine};}
static unsigned occurrences(StringRef s,StringRef needle){unsigned n=0;for(size_t p=0;(p=s.find(needle,p))!=StringRef::npos;p+=needle.size())++n;return n;}
static DictionaryAttr header(CircuitOp c){DictionaryAttr result;for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations"))if(auto row=dyn_cast<DictionaryAttr>(attr))if(row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&row.getAs<StringAttr>("fileSuffix")==".const.h"){check(!result,"duplicate constructor output");result=row;}return result;}
int main(int argc,char **argv){try{
 check(argc==4,"input, output-prefix, control-bits");MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();OpBuilder b(&ctx);auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"invalid source");auto input=*root->getOps<CircuitOp>().begin();unsigned bits=std::stoul(argv[3]),id=bits==12?1:12,positives=0,negatives=0;std::string error,prefix=argv[2];
 auto target="~"+input.getName().str()+"|Literal>clock\\\"\n";std::filesystem::create_directories(prefix);
 for(unsigned channels:{1u,2u,4u})for(unsigned seed=0;seed<3;++seed){
  if(channels!=1&&seed!=0)continue;
  OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto [control,engine]=owners(c);c->setAttr("goldengate.hostMemoryChannels",b.getI32IntegerAttr(channels));c->setAttr("goldengate.hostMemoryConnectedChannels",b.getI32IntegerAttr(1));
  auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows;
  for(auto attr:raw){auto row=dyn_cast<DictionaryAttr>(attr);if(row&&row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&row.getAs<StringAttr>("fileSuffix")==".const.h"){
    if(seed==1)continue;
    if(seed==2){NamedAttrList empty(row);empty.set("body",b.getStringAttr(""));empty.erase("goldengate.fpgaManagedStreamHeader");attr=empty.getDictionary(&ctx);}
   }rows.push_back(attr);}
  c->setAttr("rawAnnotations",b.getArrayAttr(rows));raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");
  std::map<std::string,std::string> old;for(auto m:c.getOps<FModuleOp>())old[m.getName().str()]=dump(m);
  SmallVector<std::string> expected{"SimulationMaster_0"};std::map<std::string,unsigned> ordinals;
  for(auto attr:raw){auto row=dyn_cast<DictionaryAttr>(attr);if(row&&row.getAs<StringAttr>("class")==goldengate::AnnotationClasses::BridgeIO){auto full=row.getAs<StringAttr>("widgetClass").getValue();auto cls=full.rsplit('.').second.str();expected.push_back(cls+"_"+std::to_string(ordinals[cls]++));}}
  expected.push_back("LoadMemWidget_0");expected.push_back("FPGAManagedStreamEngine_0");check(expected.size()==12,"fixture must cover all twelve widget kinds");
  check(succeeded(goldengate::prepareFPGAManagedDriverHeaders(c,c.getName(),control,engine,target,error)),error);check(succeeded(verify(c)),"invalid published circuit");
  for(auto m:c.getOps<FModuleOp>())check(old.at(m.getName().str())==dump(m),"publication changed hardware");
  auto out=header(c);auto metadata=out.getAs<DictionaryAttr>("goldengate.fpgaManagedDriverHeader");check(bool(metadata)&&metadata.getAs<StringAttr>("name")==target,"lost literal original target name");
  auto widgets=metadata.getAs<ArrayAttr>("widgets");check(widgets.size()==expected.size(),"missing registry identities");for(unsigned i=0;i<expected.size();++i)check(widgets[i]==b.getStringAttr(expected[i]),"registry order differs from source registration");
  auto body=out.getAs<StringAttr>("body").getValue();check(occurrences(body,"registry.add_widget(")==12,"missing or duplicate runtime constructor");check(!body.contains("still pending")&&!body.contains("#include \"print-bridge-decoders.h\"")&&body.contains("#ifndef GOLDENGATE_PRINT_BRIDGE_DECODERS"),"incomplete decoder or interface publication");
  check(occurrences(body,"#ifdef GET_MANAGED_STREAM_CONSTRUCTOR")==1&&occurrences(body,"#ifdef GET_CORE_CONSTRUCTOR")==2,"incorrect runtime construction phases");
  // Every unrelated archive entry retains exact attribute identity.
  SmallVector<Attribute> before,after;for(auto a:raw){auto d=dyn_cast<DictionaryAttr>(a);if(!d||d.getAs<StringAttr>("class")!=goldengate::AnnotationClasses::OutputFile)before.push_back(a);}
  for(auto a:c->getAttrOfType<ArrayAttr>("rawAnnotations")){auto d=dyn_cast<DictionaryAttr>(a);if(!d||d.getAs<StringAttr>("class")!=goldengate::AnnotationClasses::OutputFile)after.push_back(a);}check(before==after,"publication changed retained constructors/clocks/channel literals");
  std::map<std::string,std::string> files;for(auto a:c->getAttrOfType<ArrayAttr>("rawAnnotations")){auto d=dyn_cast<DictionaryAttr>(a);if(d&&d.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile){auto suffix=d.getAs<StringAttr>("fileSuffix");check(files.emplace(suffix.getValue().str(),d.getAs<StringAttr>("body").getValue().str()).second,"duplicate output suffix");}}
  check(files.size()==4&&files.count(".const.h")&&files.count(".const.vh")&&files.count(".partition.const.h")&&files.at(".peer2peer.const.yaml").empty(),"incomplete output set");
  auto directory=prefix+"/channels"+std::to_string(channels)+"-seed"+std::to_string(seed);std::filesystem::create_directories(directory);check(succeeded(goldengate::emitOutputFiles(c,directory,"Target",error)),error);
  auto prior=dump(c);error.clear();check(failed(goldengate::prepareFPGAManagedDriverHeaders(c,c.getName(),control,engine,target,error))&&!error.empty()&&dump(c)==prior,"repeat publication is not atomic");++negatives;
  check(succeeded(goldengate::attachFPGAManagedTopShell(c,c.getName(),control,engine,error)),error);if(bits==12&&channels==1)check(succeeded(goldengate::assembleVitisShim(c,error)),error);
  check(succeeded(verify(c)),"invalid graph after publication and shell");check(header(c).getAs<StringAttr>("body").getValue()==body&&header(c).getAs<DictionaryAttr>("goldengate.fpgaManagedDriverHeader").getAs<StringAttr>("name")==target,"shell retargeted literal driver/target content");
  if(channels==1&&seed==0)save(prefix+"/published-platform.mlir",dump(c));
  llvm::json::Object cfg{{"controlAddressBits",bits},{"controlIDBits",id},{"memoryChannels",channels},{"target",target}};save(directory+"/expected.json",llvm::formatv("{0:2}",llvm::json::Value(std::move(cfg))).str());++positives;llvm::outs()<<"PASS complete publication channels="<<channels<<" seed="<<seed<<"\n";llvm::outs().flush();
 }
 auto reject=[&](CircuitOp c,StringRef boundary,FModuleOp control,FModuleOp engine,StringRef label,StringRef requested){auto before=dump(c);error.clear();check(failed(goldengate::prepareFPGAManagedDriverHeaders(c,boundary,control,engine,requested,error))&&!error.empty()&&dump(c)==before,"non-atomic rejection: "+label.str());++negatives;llvm::outs()<<"PASS reject "<<label<<": "<<error<<"\n";llvm::outs().flush();};
 auto [control,engine]=owners(input);reject(input,"",control,engine,"empty-boundary",target);reject(input,"wrong",control,engine,"wrong-boundary",target);reject(input,input.getName(),control,engine,"empty-target","");std::string nul("bad\0name",8);reject(input,input.getName(),control,engine,"NUL-target",nul);
 {OwningOpRef<CircuitOp> foreign(cast<CircuitOp>(input->clone()));auto [ctrl,eng]=owners(*foreign);reject(input,input.getName(),ctrl,eng,"foreign-owners",target);}
 for(unsigned mode=0;mode<20;++mode){
  OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto [ctrl,eng]=owners(c);auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());bool changed=false;
  if(mode<7)for(auto &a:rows)if(auto d=dyn_cast<DictionaryAttr>(a);d&&d.getAs<StringAttr>("class")==goldengate::AnnotationClasses::OutputFile&&d.getAs<StringAttr>("fileSuffix")==".const.h"){
   NamedAttrList n(d);if(mode==0)n.set("body",b.getStringAttr("unvalidated previous constructors"));if(mode==1)n.erase("goldengate.fpgaManagedStreamHeader");if(mode==2)n.set("goldengate.fpgaManagedStreamHeader",b.getBoolAttr(false));if(mode==3)n.set("goldengate.masterHeader",b.getBoolAttr(true));if(mode==4)n.erase("body");if(mode==5)n.set("target",b.getStringAttr("~invalid|invalid>port"));if(mode==6)n.set("body",b.getStringAttr(""));a=n.getDictionary(&ctx);changed=true;break;
  }
  if(mode==7){rows.push_back(header(c));changed=true;}
  if(mode>=8&&mode<=10){const char *suffix[]={".const.vh",".partition.const.h",".peer2peer.const.yaml"};rows.push_back(b.getDictionaryAttr({b.getNamedAttr("class",b.getStringAttr(goldengate::AnnotationClasses::OutputFile)),b.getNamedAttr("fileSuffix",b.getStringAttr(suffix[mode-8])),b.getNamedAttr("body",b.getStringAttr(""))}));changed=true;}
  if(mode==11){rows.push_back(b.getDictionaryAttr({}));changed=true;}
  if(mode==12)for(auto &a:rows)if(auto d=dyn_cast<DictionaryAttr>(a);d&&d.getAs<StringAttr>("class")==goldengate::AnnotationClasses::BridgeIO){NamedAttrList n(d);n.set("widgetClass",b.getStringAttr("test.UnimplementedBridge"));a=n.getDictionary(&ctx);changed=true;break;}
  if(mode==13)for(auto &a:rows)if(auto d=dyn_cast<DictionaryAttr>(a);d&&d.getAs<StringAttr>("class")==goldengate::AnnotationClasses::BridgeIO&&d.getAs<StringAttr>("widgetClass")==goldengate::AnnotationClasses::PrintBridgeModule){NamedAttrList n(d);n.set("class",b.getStringAttr("test.RemovedPrint"));a=n.getDictionary(&ctx);changed=true;break;}
  c->setAttr("rawAnnotations",b.getArrayAttr(rows));
  if(mode==14){named(c,"GGPrintBridgeHostWrapper")->removeAttr("goldengate.printHostBindings");changed=true;}
  if(mode==15){auto bank=named(c,"GGSimulationMasterBank");for(auto wire:bank.getOps<StrictConnectOp>())if(wire.getSrc().getDefiningOp<RegResetOp>()){auto type=dyn_cast<UIntType>(wire.getSrc().getType());check(bool(type)&&type.getWidth().has_value(),"invalid register fixture");b.setInsertionPoint(wire);wire->setOperand(1,b.create<ConstantOp>(wire.getLoc(),type,APInt(*type.getWidth(),0)));changed=true;break;}}
  if(mode==16){c->setAttr("goldengate.hostMemoryIDBits",b.getI32IntegerAttr(17));changed=true;}
  if(mode==17){auto top=named(c,c.getName());top.insertPorts({{top.getNumPorts(),PortInfo(b.getStringAttr("forgottenInput"),UIntType::get(&ctx,1),Direction::In)}});changed=true;}
  if(mode==18){auto top=named(c,c.getName());b.setInsertionPointToEnd(top.getBodyBlock());b.create<InstanceOp>(top.getLoc(),eng,"duplicateEngine");changed=true;}
  if(mode==19){auto top=named(c,c.getName());b.setInsertionPointToEnd(top.getBodyBlock());Value value;for(auto [i,p]:llvm::enumerate(top.getPorts()))if(p.name=="fpga_managed")value=top.getArgument(i);check(bool(value),"missing DMA");value=b.create<SubfieldOp>(top.getLoc(),value,"aw");value=b.create<SubfieldOp>(top.getLoc(),value,"valid");b.create<StrictConnectOp>(top.getLoc(),value,b.create<ConstantOp>(top.getLoc(),UIntType::get(&ctx,1),APInt(1,0)));changed=true;}
  check(changed,"negative did not mutate source");reject(c,c.getName(),ctrl,eng,"mutation-"+std::to_string(mode),target);
 }
 save(prefix+"/run.json",llvm::formatv("{0:2}",llvm::json::Value(llvm::json::Object{{"passed",true},{"publicationCases",positives},{"atomicNegatives",negatives},{"widgetKinds",12},{"fullPlatformComplete",false}})).str());return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
