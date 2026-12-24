#include "goldengate/FPGAManagedTopShell.h"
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
int main(int argc,char **argv){try{
 if(argc!=3)return 2;MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"invalid input");auto input=*root->getOps<CircuitOp>().begin();std::string error,prefix=argv[2];unsigned positives=0,negatives=0;OpBuilder b(&ctx);
 for(unsigned channels:{1u,2u,4u}) {
  OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto [control,engine]=owners(c);
  c->setAttr("goldengate.hostMemoryChannels",b.getI32IntegerAttr(channels));c->setAttr("goldengate.hostMemoryConnectedChannels",b.getI32IntegerAttr(1));
  std::string old=c.getName().str();auto literal=b.getStringAttr("~"+old+"|"+old+">hostClock");NamedAttrList marker;marker.set("class",b.getStringAttr("test.FPGAShellLiterals"));marker.set("target",literal);
  for(auto key:{"body","format","name","globalName","localName","channelName"})marker.set(key,literal);
  for(auto key:{"widgetConstructorKey","clockInfo","channelMapping"})marker.set(key,b.getDictionaryAttr({b.getNamedAttr("name",literal)}));
  auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());auto expected=marker.getDictionary(&ctx);rows.push_back(expected);c->setAttr("rawAnnotations",b.getArrayAttr(rows));
  std::map<std::string,std::string> before;for(auto m:c.getOps<FModuleOp>())before[m.getName().str()]=dump(m);
  auto result=goldengate::attachFPGAManagedTopShell(c,old,control,engine,error);check(succeeded(result),"shell positive "+std::to_string(channels)+": "+error);check(succeeded(verify(c)),"shell output invalid FIRRTL");
  auto top=named(c,"FPGATop");check(c.getName()=="FPGATop"&&top&&top.getNumPorts()==channels+4,"wrong shell ports");
  check(top.getPortName(0)=="clock"&&top.getPortName(1)=="reset"&&top.getPortName(2)=="ctrl"&&top.getPortName(top.getNumPorts()-1)=="fpga_managed_axi4","wrong source shell ABI order");
  for(auto [name,text]:before)check(dump(named(c,name))==text,"shell changed existing module: "+name);
  unsigned clockSources=0,markers=0;
  for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations")){auto row=cast<DictionaryAttr>(attr);auto cls=row.getAs<StringAttr>("class");
   if(cls==goldengate::AnnotationClasses::HostClockSource){++clockSources;check(row.getAs<StringAttr>("target")=="~FPGATop|FPGATop>clock","wrong shell clock source");}
   if(cls=="test.FPGAShellLiterals"){++markers;check(row.getAs<StringAttr>("target")=="~FPGATop|FPGATop>clock","clock target not transferred");for(auto item:expected)if(item.getName().getValue()!="target")check(row.get(item.getName())==item.getValue(),"shell changed literal text");}
  }
  check(clockSources==1&&markers==1,"shell annotation count changed");
  unsigned aggregate=0,ready=0,invalid=0;for(auto x:top.getOps<ConnectOp>()){if(x.getSrc().getDefiningOp<InvalidValueOp>())++invalid;else ++aggregate;}for(auto x:top.getOps<StrictConnectOp>()){auto k=x.getSrc().getDefiningOp<ConstantOp>();check(k&&k.getValue().isZero(),"unused memory tie-off not zero");++ready;}
  check(aggregate==5&&ready==5*(channels-1)&&invalid==3*(channels-1),"unused memory or public routing differs from source");
  auto state=dump(c);error.clear();check(failed(goldengate::attachFPGAManagedTopShell(c,c.getName(),control,engine,error))&&!error.empty()&&state==dump(c),"repeated shell not atomic");++negatives;
  save(prefix+"."+std::to_string(channels)+".mlir",dump(c));++positives;llvm::outs()<<"PASS ordinary FPGA shell: "<<channels<<" physical channels, exact forwarding/tie-offs, "<<before.size()<<" old modules preserved, literal annotations retained\n";llvm::outs().flush();
 }
 auto reject=[&](CircuitOp c,StringRef name,StringRef label){auto [control,engine]=owners(c);auto before=dump(c);error.clear();check(failed(goldengate::attachFPGAManagedTopShell(c,name,control,engine,error))&&!error.empty()&&before==dump(c),"shell rejection not atomic: "+label.str());++negatives;llvm::outs()<<"PASS reject "<<label<<": "<<error<<'\n';llvm::outs().flush();};
 reject(input,"","empty-boundary");reject(input,"wrong","wrong-boundary");
 for(unsigned mode=0;mode<11;++mode){OwningOpRef<CircuitOp> copy(cast<CircuitOp>(input->clone()));auto c=*copy;auto top=named(c,c.getName());bool changed=false;b.setInsertionPointToEnd(top.getBodyBlock());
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
  check(changed&&succeeded(verify(c)),"shell negative must mutate valid FIRRTL");reject(c,c.getName(),"mutation-"+std::to_string(mode));
 }
 llvm::json::Object proof{{"passed",true},{"physicalChannelCases",positives},{"atomicNegatives",negatives},{"fullPlatformComplete",false}};save(prefix+".json",llvm::formatv("{0:2}",llvm::json::Value(std::move(proof))).str());return 0;
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
