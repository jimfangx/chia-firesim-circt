from pathlib import Path
p=Path('sims/firesim/sim/goldengate-circt/test/Transforms/FASEDMultiIngressTest.cpp');s=p.read_text().replace('helperConnections(CircuitOp c,FModuleOp owner,unsigned index) {','helperConnections(CircuitOp c,FModuleOp owner,unsigned index,bool includeAll=false) {')
old='''    if(StringRef(d).starts_with("helper.")||StringRef(v).starts_with("helper.")||(owner.getName().contains("FASEDIngressIssueWrapper")&&(StringRef(d).starts_with("sim.fased_host_transactions.")||StringRef(v).starts_with("sim.fased_host_transactions."))))result.insert(d+" <- "+v);'''
new='''    std::function<void(Type,std::string,bool)> leaves=[&](Type type,std::string path,bool flip) {
      if(auto bundle=dyn_cast<BundleType>(type)){for(auto e:bundle.getElements())leaves(e.type,path+"."+e.name.getValue().str(),flip^e.isFlip);return;}
      if(auto vector=dyn_cast<FVectorType>(type)){for(unsigned i=0;i<vector.getNumElements();++i)leaves(vector.getElementType(),path+"["+std::to_string(i)+"]",flip);return;}
      auto dest=d+path,source=v+path;if(flip)std::swap(dest,source);
      if(includeAll||StringRef(dest).starts_with("helper.")||StringRef(source).starts_with("helper.")||(owner.getName().contains("FASEDIngressIssueWrapper")&&(StringRef(dest).starts_with("sim.fased_host_transactions.")||StringRef(source).starts_with("sim.fased_host_transactions."))))result.insert(dest+" <- "+source);
    };leaves(dest.getType(),"",false);'''
assert old in s;s=s.replace(old,new)
at=s.index('static unsigned checkIngressReplay(')
block=r'''
static void checkDeadlockContext(CircuitOp c,unsigned index) {
  auto gates=named(c,goldengate::indexedFASEDName("GGFASEDIngressAW",index));std::map<std::string,FModuleOp> defs;for(auto m:c.getOps<FModuleOp>())defs.emplace(m.getName().str(),m);
  std::map<Operation*,unsigned> memo;std::set<Operation*> active;
  std::function<unsigned(FModuleOp)> count=[&](FModuleOp m){if(auto it=memo.find(m.getOperation());it!=memo.end())return it->second;require(active.insert(m.getOperation()).second,"recursive ingress hierarchy");unsigned result=m==gates;for(auto inst:m.getOps<InstanceOp>())if(auto it=defs.find(inst.getModuleName().str());it!=defs.end())result=std::min(2u,result+count(it->second));active.erase(m.getOperation());memo[m.getOperation()]=result;return result;};
  auto parent=named(c,c.getName());require(count(parent)==1,"ingress gates need one live path");bool root=true;
  const auto context=goldengate::indexedFASEDName("fased_ingress_deadlock_context",index);
  while(parent!=gates) {
    InstanceOp next;for(auto inst:parent.getOps<InstanceOp>())if(auto it=defs.find(inst.getModuleName().str());it!=defs.end()&&count(it->second)){require(!next,"ambiguous live ingress path");next=inst;}
    require(bool(next),"broken live ingress path");auto child=defs.at(next.getModuleName().str());auto input=portNumber(child,context);auto type=cast<BundleType>(child.getPortType(input));auto connections=helperConnections(c,parent,index,true);
    const auto prefix=next.getName()=="sim"?"sim.":"helper.";
    for(StringRef field:{"relaxed","awEmpty","wEmpty","orderValid"}) {
      if(!type.getElement(field))continue;std::string source;
      if(field=="orderValid") {
        bool parentHasOrder=false;
        for(auto p:parent.getPorts())if(p.name==context)parentHasOrder=bool(cast<BundleType>(p.type).getElement("orderValid"));
        source=parentHasOrder?"port.fased_ingress_deadlock_context.orderValid":std::string(prefix)+"fased_ingress_order.valid";
      } else source=root?(field=="relaxed"?"port.fased_ingress_relaxed":"port.fased_ingress_credits."+field.str()):"port.fased_ingress_deadlock_context."+field.str();
      require(connections.count(std::string(prefix)+"fased_ingress_deadlock_context."+field.str()+" <- "+source)==1,"cross-model or missing deadlock context driver");
    }
    parent=child;root=false;
  }
  for(StringRef base:{"GGFASEDIngressAW","GGFASEDIngressCredits","GGFASEDIngressIssue","GGFASEDIngressDeadlock"}) {
    auto target=named(c,goldengate::indexedFASEDName(base,index));memo.clear();
    std::function<unsigned(FModuleOp)> uses=[&](FModuleOp m){if(auto it=memo.find(m.getOperation());it!=memo.end())return it->second;require(active.insert(m.getOperation()).second,"recursive helper path");unsigned result=m==target;for(auto inst:m.getOps<InstanceOp>())if(auto it=defs.find(inst.getModuleName().str());it!=defs.end())result=std::min(2u,result+uses(it->second));active.erase(m.getOperation());memo[m.getOperation()]=result;return result;};require(uses(named(c,c.getName()))==1,"ingress helper needs unique live path");
  }
}
'''
s=s[:at]+block+s[at:];s=s.replace('unsigned matched=0;','unsigned matched=0;',1).replace('matched+=checkIngressReplay(c,i,count);','matched+=checkIngressReplay(c,i,count);checkDeadlockContext(c,i);')
s=s.replace('checkIngressReplay(c,i,count);++models;','checkIngressReplay(c,i,count);checkDeadlockContext(c,i);++models;');p.write_text(s)
