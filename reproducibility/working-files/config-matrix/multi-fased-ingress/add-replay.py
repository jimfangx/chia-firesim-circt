from pathlib import Path
p=Path('sims/firesim/sim/goldengate-circt/test/Transforms/FASEDMultiIngressTest.cpp');s=p.read_text();at=s.index('int main(int argc,char **argv) {')
block=r'''
static std::string normalizeModelName(StringRef name,unsigned index) {
  if(!index)return name.str();auto suffix="_"+std::to_string(index);
  if((name.starts_with("GGFASEDIngress")||name.starts_with("fased_"))&&name.ends_with(suffix))return name.drop_back(suffix.size()).str();return name.str();
}
static std::string canonicalIngress(FModuleOp module,unsigned index) {
  auto copy=cast<FModuleOp>(module->clone());OpBuilder b(module.getContext());
  std::function<Attribute(Attribute)> rewrite=[&](Attribute a)->Attribute {
    if(auto v=dyn_cast<StringAttr>(a))return b.getStringAttr(normalizeModelName(v.getValue(),index));
    if(auto v=dyn_cast<ArrayAttr>(a)){SmallVector<Attribute> xs;for(auto x:v)xs.push_back(rewrite(x));return b.getArrayAttr(xs);}return a;
  };
  copy->walk([&](Operation *op){NamedAttrList attrs;for(auto a:op->getAttrs())attrs.set(a.getName(),rewrite(a.getValue()));op->setAttrs(attrs.getDictionary(module.getContext()));});
  auto text=canonicalModule(copy);copy.erase();return text;
}
static std::multiset<std::string> helperConnections(CircuitOp c,FModuleOp owner,unsigned index) {
  std::function<std::string(Value)> label=[&](Value value)->std::string {
    if(auto arg=dyn_cast<BlockArgument>(value))return "port."+normalizeModelName(owner.getPortName(arg.getArgNumber()),index);
    if(auto f=value.getDefiningOp<SubfieldOp>())return label(f.getInput())+"."+f.getFieldName().str();
    if(auto instance=value.getDefiningOp<InstanceOp>()) {
      auto result=cast<OpResult>(value);auto def=named(c,instance.getModuleName());
      return (instance.getName()=="sim"?"sim.":"helper.")+normalizeModelName(def.getPortName(result.getResultNumber()),index);
    }
    throw std::runtime_error("unexpected wrapper connection expression");
  };
  std::multiset<std::string> result;
  for(auto &op:*owner.getBodyBlock()) {
    Value dest,source;if(auto x=dyn_cast<ConnectOp>(op)){dest=x.getDest();source=x.getSrc();}else if(auto x=dyn_cast<StrictConnectOp>(op)){dest=x.getDest();source=x.getSrc();}else continue;
    auto d=label(dest),v=label(source);
    if(d.starts_with("helper.")||v.starts_with("helper.")||d.starts_with("sim.fased_host_transactions.")||v.starts_with("sim.fased_host_transactions."))result.insert(d+" <- "+v);
  }return result;
}
static unsigned checkIngressReplay(CircuitOp c,unsigned index,unsigned count) {
  auto key=named(c,goldengate::indexedFASEDName("GGFASEDTokenEngine",index))->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor");
  auto geometry=goldengate::getFASEDGeometryFromConstructor(key);auto *ctx=c.getContext();OpBuilder b(ctx);bool selected=c.getName().starts_with("GGSelectedPrint");
  auto root=fixture(*ctx,true,selected,false,geometry.addrBits,false,geometry.dataBits,geometry.idBits);auto single=*root->getOps<CircuitOp>().begin();
  auto raw=single->getAttrOfType<ArrayAttr>("rawAnnotations");SmallVector<Attribute> rows(raw.begin(),raw.end());NamedAttrList row(cast<DictionaryAttr>(rows[0]));row.set("widgetConstructorKey",key);rows[0]=row.getDictionary(ctx);single->setAttr("rawAnnotations",b.getArrayAttr(rows));
  single->setAttr("goldengate.fasedBaseCapacity",c->getAttr("goldengate.fasedBaseCapacity"));std::string error;
  for(auto stage:stages)requirePass(stage(single,error),error);require(succeeded(verify(*root)),"invalid isolated ingress replay");
  unsigned limit,width;requirePass(goldengate::getFASEDRequestLimitProfile(c,key,limit,width,error),error);
  SmallVector<std::string> helpers{"GGFASEDIngressAWQueue"+std::to_string(limit),"GGFASEDIngressAW","GGFASEDIngressWQueue"+std::to_string(2*geometry.writeBeats),"GGFASEDIngressARQueue4","GGFASEDIngressCredits","GGFASEDIngressOrder"+std::to_string(2*limit),"GGFASEDIngressIssue","GGFASEDIngressDeadlock"};
  for(auto &name:helpers) {
    auto actual=canonicalIngress(named(c,goldengate::indexedFASEDName(name,index)),index),expected=canonicalIngress(named(single,name),0);
    if(actual!=expected){std::error_code ec;llvm::raw_fd_ostream out("/tmp/multi-fased-ingress-replay-mismatch.mlir",ec);if(!ec)out<<"// actual\n"<<actual<<"\n// expected\n"<<expected;}
    require(actual==expected,"isolated ingress helper differs: "+name);
  }
  for(StringRef name:{"AW","W","AR","Credits","Order","Issue"}) {
    auto base="GG"+std::string(selected?"SelectedPrint":"")+"FASEDIngress"+name.str()+"Wrapper";
    auto owner=named(c,index+1==count?base:base+"_"+std::to_string(index));
    require(helperConnections(c,owner,index)==helperConnections(single,named(single,base),0),"isolated ingress wrapper routes differ: "+name.str());
  }return helpers.size();
}
static void checkIngressProduction(MLIRContext &ctx,const char *annotationFile,const char *irFile,const char *outputFile) {
  auto source=llvm::MemoryBuffer::getFile(annotationFile);require(bool(source),"source annotation input");auto json=llvm::json::parse((*source)->getBuffer());require(bool(json)&&json->getAsArray(),"source annotations array");
  OpBuilder b(&ctx);std::multiset<std::string> expected;
  for(auto &v:*json->getAsArray())if(auto row=v.getAsObject())if(auto widget=row->getString("widgetClass");widget&&*widget=="midas.models.FASEDMemoryTimingModel")expected.insert(snapshotAttr(importConstructor(*row->get("widgetConstructorKey"),b)));
  auto root=parseSourceFile<ModuleOp>(irFile,&ctx);require(bool(root)&&succeeded(verify(*root)),"production ingress snapshot invalid");auto c=*root->getOps<CircuitOp>().begin();unsigned count;std::string error;requirePass(goldengate::getFASEDModelCount(c,count,error),error);unsigned matched=0;
  for(unsigned i=0;i<count;++i){auto key=named(c,goldengate::indexedFASEDName("GGFASEDTokenEngine",i))->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor");auto it=expected.find(snapshotAttr(key));require(it!=expected.end(),"source constructor changed");expected.erase(it);matched+=checkIngressReplay(c,i,count);}
  require(expected.empty(),"source models disappeared");std::error_code ec;llvm::raw_fd_ostream out(outputFile,ec);require(!ec,"production ingress report output");out<<llvm::formatv("{0:2}",llvm::json::Value(llvm::json::Object{{"passed",true},{"models",count},{"exact_helper_body_matches",matched},{"wrapper_route_matches",6*count},{"source_constructors_preserved",true}}))<<'\n';
}
'''
# Attribute printer has no existing helper.
block=block.replace('static void checkIngressProduction(', 'static std::string snapshotAttr(Attribute attr){std::string text;llvm::raw_string_ostream os(text);attr.print(os);return os.str();}\nstatic void checkIngressProduction(')
s=s[:at]+block+s[at:];s=s.replace('if(argc==4) {','if(argc==5&&StringRef(argv[1])=="--check-production"){checkIngressProduction(ctx,argv[2],argv[3],argv[4]);return 0;}\n    if(argc==4) {',1)
s=s.replace('++models;','checkIngressReplay(c,i,count);++models;',1);p.write_text(s)
p=Path('sims/firesim/sim/goldengate-circt/lib/Transforms/FASEDIngressWQueue.cpp');s=p.read_text().replace('FASED constructor maxWriteTransfer=8 (W depth = twice maxWriteLength).','FASED W depth is twice the constructor maxWriteTransfer.').replace('FASED W ingress currently supports the recorded maxWriteTransfer=8 profile','FASED W ingress needs a positive maxWriteTransfer no larger than 256');p.write_text(s)
