#include "goldengate/FPGAManagedDriverHeader.h"
#include "goldengate/RetainedAnnotationLiterals.h"
#include "goldengate/AnnotationClasses.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/FormatVariadic.h"
#include "llvm/Support/raw_ostream.h"
#include <map>
#include <set>
#include <stdexcept>
using namespace mlir;using namespace circt::firrtl;
static void check(bool x,const std::string &s){if(!x)throw std::runtime_error(s);}
static FModuleOp find(CircuitOp c,StringRef n){for(auto m:c.getOps<FModuleOp>())if(m.getName()==n)return m;return {};}
static std::string dump(Operation *op){std::string s;llvm::raw_string_ostream out(s);op->print(out,OpPrintingFlags().useLocalScope().assumeVerified());return s;}
static std::pair<FModuleOp,FModuleOp> owners(CircuitOp c){FModuleOp control,engine;for(auto m:c.getOps<FModuleOp>()){if(m->hasAttr("goldengate.fpgaManagedControlRouting"))control=m;if(m->hasAttr("goldengate.fpgaManagedStreamEngine"))engine=m;}return {control,engine};}
int main(int argc,char **argv){try{
 check(argc==3,"usage production.mlir proof.json");MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();OpBuilder b(&ctx);auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);check(bool(root),"parse production graph");auto c=*root->getOps<CircuitOp>().begin();auto fpga=find(c,"FPGATop"),vitis=find(c,"VitisShim");check(bool(fpga)&&bool(vitis),"actual complete production shells required");
 std::string boundary;for(auto instance:fpga.getOps<InstanceOp>())if(instance.getName()=="sim"){check(boundary.empty(),"ambiguous platform source");boundary=instance.getModuleName().str();}check(!boundary.empty(),"missing real pre-shell boundary");
 vitis.erase();fpga.erase();auto old="~"+c.getName().str(),next="~"+boundary;
 std::function<Attribute(Attribute)> retarget=[&](Attribute attr)->Attribute{
  if(auto s=dyn_cast<StringAttr>(attr)){auto v=s.getValue();if(v==old)return b.getStringAttr(next);if(v.consume_front(old+"|"))return b.getStringAttr(next+"|"+v.str());return attr;}
  if(auto a=dyn_cast<ArrayAttr>(attr)){SmallVector<Attribute> out;for(auto v:a)out.push_back(retarget(v));return b.getArrayAttr(out);}
  if(auto d=dyn_cast<DictionaryAttr>(attr)){NamedAttrList out;for(auto v:d)out.set(v.getName(),goldengate::isRetainedAnnotationLiteral(v.getName().getValue())?v.getValue():retarget(v.getValue()));return out.getDictionary(&ctx);}return attr;};
 SmallVector<Attribute> rows;const std::set<std::string> owned{".const.h",".const.vh",".partition.const.h",".peer2peer.const.yaml"};
 for(auto attr:c->getAttrOfType<ArrayAttr>("rawAnnotations")){
  auto d=dyn_cast<DictionaryAttr>(attr);auto suffix=d?d.getAs<StringAttr>("fileSuffix"):StringAttr{};if(suffix&&owned.count(suffix.getValue().str()))continue;
  auto cls=d?d.getAs<StringAttr>("class"):StringAttr{};
  if(cls==goldengate::AnnotationClasses::HostClock||cls==goldengate::AnnotationClasses::HostReset) {
   bool clock=cls==goldengate::AnnotationClasses::HostClock;
   check(d.getAs<StringAttr>("target").getValue()==old+"|FPGATop>"+(clock?"clock":"reset"),"unexpected actual physical host identity");
   NamedAttrList restored(d);restored.set("target",b.getStringAttr(next+"|"+boundary+">"+(clock?"hostClock":"hostReset")));rows.push_back(restored.getDictionary(&ctx));continue;
  }
  auto target=d?d.getAs<StringAttr>("target"):StringAttr{};if(target&&(target.getValue().contains("|FPGATop>")||target.getValue().contains("|VitisShim>")))continue;
  rows.push_back(retarget(attr));
 }
 c.setName(boundary);c->setAttr("rawAnnotations",b.getArrayAttr(rows));check(succeeded(verify(c)),"restored pre-shell graph invalid");
 std::map<std::string,std::string> hardware;for(auto m:c.getOps<FModuleOp>())hardware[m.getName().str()]=dump(m);
 std::string error;OwningOpRef<CircuitOp> positive(cast<CircuitOp>(c->clone()));auto [control,engine]=owners(*positive);check(succeeded(goldengate::prepareFPGAManagedDriverHeaders(*positive,boundary,control,engine,"~Literal|Original>name",error)),error);
 for(auto m:positive->getOps<FModuleOp>())check(hardware.at(m.getName().str())==dump(m),"publication changed executable hardware");
 unsigned negatives=0,hosts=0;llvm::json::Array reasons;
 for(auto source:c.getOps<FModuleOp>()){
  StringRef tag;if(source->hasAttr("goldengate.assertionHost"))tag="goldengate.assertionHost";else if(source->hasAttr("goldengate.autocounterHost"))tag="goldengate.autocounterHost";else continue;++hosts;
  for(unsigned mode=0;mode<6;++mode){OwningOpRef<CircuitOp> copy(cast<CircuitOp>(c->clone()));auto cc=*copy;auto [ctrl,eng]=owners(cc);auto host=find(cc,source.getName());auto info=host->getAttrOfType<DictionaryAttr>(tag);auto bank=find(cc,info.getAs<StringAttr>("bankModule").getValue()),mcr=find(cc,info.getAs<StringAttr>("mcrModule").getValue());bool changed=false;
   if(mode==0){NamedAttrList n(info);n.set("idBits",b.getI64IntegerAttr(12));host->setAttr(tag,n.getDictionary(&ctx));changed=true;}
   if(mode==1||mode==2||mode==3){auto owner=mode==1?bank:mode==2?host:mcr;
    owner.walk([&](Operation *op){if(changed||!isa<ConnectOp,StrictConnectOp>(op))return;auto src=op->getOperand(1);auto type=dyn_cast<UIntType>(src.getType());if(type&&type.getWidth()&&(src.getDefiningOp<RegResetOp>()||src.getDefiningOp<ConstantOp>()||(mode==2&&isa<BlockArgument>(src)))){b.setInsertionPoint(op);op->setOperand(1,b.create<ConstantOp>(op->getLoc(),type,APInt(*type.getWidth(),1)));changed=true;}});
   }
   if(mode==4){auto top=find(cc,boundary);b.setInsertionPointToEnd(top.getBodyBlock());b.create<InstanceOp>(top.getLoc(),host,"duplicateInstrumentation");changed=true;}
   if(mode==5){cc.walk([&](InstanceOp instance){if(changed||instance.getModuleName()!=host.getName())return;auto parent=instance->getParentOfType<FModuleOp>();for(auto wire:parent.getOps<ConnectOp>())if(wire.getDest()==instance.getResult(1)){b.setInsertionPoint(wire);wire->setOperand(1,b.create<ConstantOp>(wire.getLoc(),UIntType::get(&ctx,1),APInt(1,0)));changed=true;break;}});}
   check(changed,"negative mutation did not change instrumentation");auto before=dump(cc);error.clear();check(failed(goldengate::prepareFPGAManagedDriverHeaders(cc,boundary,ctrl,eng,"Target",error)),"accepted instrumentation mutation "+std::to_string(mode));check(dump(cc)==before,"failed publication changed caller graph");reasons.push_back(llvm::json::Object{{"host",source.getName().str()},{"mutation",mode},{"reason",error}});++negatives;
  }
 }
 check(hosts>0,"real nonempty instrumentation required");std::error_code ec;llvm::raw_fd_ostream out(argv[2],ec);check(!ec,"proof output");out<<llvm::formatv("{0:2}",llvm::json::Value(llvm::json::Object{{"passed",true},{"instrumentationHosts",hosts},{"atomicNegatives",negatives},{"moduleBodiesPreserved",int64_t(hardware.size())},{"reasons",std::move(reasons)}}))<<'\n';llvm::outs()<<"Native publication: "<<hosts<<" actual instrumentation hosts, "<<negatives<<" atomic rejections\n";
}catch(const std::exception &e){llvm::errs()<<e.what()<<'\n';return 1;}}
