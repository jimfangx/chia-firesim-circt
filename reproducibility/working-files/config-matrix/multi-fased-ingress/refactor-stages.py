from pathlib import Path
import re
base=Path('sims/firesim/sim/goldengate-circt/lib/Transforms')
for stem,before,after in [('AWQueue','FASEDHostOutstandingWrapper','FASEDIngressAWWrapper'),('WQueue','FASEDIngressAWWrapper','FASEDIngressWQueueWrapper'),('ARQueue','FASEDIngressWQueueWrapper','FASEDIngressARQueueWrapper'),('Credits','FASEDIngressARQueueWrapper','FASEDIngressCreditsWrapper'),('Order','FASEDIngressCreditsWrapper','FASEDIngressOrderWrapper'),('Issue','FASEDIngressOrderWrapper','FASEDIngressIssueWrapper')]:
 p=base/('FASEDIngress'+stem+'.cpp');s=p.read_text();s=s.replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDModelStage.h"')
 pattern=r'LogicalResult goldengate::(addFASEDIngress\w+)\(CircuitOp circuit,\s*std::string &error\) \{';m=re.search(pattern,s);assert m,stem;fn=m[1]
 replacement=f'''static LogicalResult {fn}One(CircuitOp circuit,unsigned modelIndex,unsigned modelCount,
    bool selected,bool validateOnly,std::string &error) {{
  using namespace goldengate;
  FASEDModelStage stage(modelIndex,modelCount,selected,validateOnly,"{before}","{after}");
  const llvm::StringRef wrapperName=stage.wrapper;
  auto modelName=[&](llvm::StringRef base){{return stage.name(base);}};'''
 s=s[:m.start()]+replacement+s[m.end():]
 if stem=='AWQueue':
  a=s.index('  for (auto module : circuit.getOps<FModuleOp>())');b=s.index('  auto geometry',a);s=s[:a]+s[b:]
 s=s.replace('goldengate::getFASEDGeometry(circuit)','stage.geometry(circuit)').replace('= getFASEDGeometry(circuit)','= stage.geometry(circuit)')
 s=re.sub(r'  const bool selected = .*?;\n','',s)
 s=re.sub(r'  const llvm::StringRef wrapperName = selected \?.*?;\n','',s,flags=re.S)
 # Existing compact functions use slightly different whitespace.
 s=re.sub(r'if\s*\(!selected\s*&&\s*circuit.getName\(\)\s*!=\s*"GGFASED\w+"\)', 'if(!stage.accepts(circuit))',s)
 s=s.replace('"GGFASEDTokenEngine"','modelName("GGFASEDTokenEngine")')
 for name in ['gateName','helperName']:
  s=re.sub(r'constexpr llvm::StringLiteral '+name+r'\s*=\s*"(GG\w+)";',r'const std::string '+name+r'=modelName("\1");',s)
 if stem in ['AWQueue','WQueue','Order']:
  s=re.sub(r'(const )?std::string (queueName|helperName)\s*=\s*"(GG\w+)"\s*\+\s*std::to_string\(([^;]*)\);',lambda m:(m[1] or '')+'std::string '+m[2]+'=modelName("'+m[3]+'"+std::to_string('+m[4]+'));',s)
 if stem=='ARQueue':s=s.replace('constexpr llvm::StringLiteral queueName = "GGFASEDIngressARQueue4";', 'const std::string queueName=modelName("GGFASEDIngressARQueue4");')
 s=s.replace('getFASEDRequestLimitProfile(circuit, ', 'getFASEDRequestLimitProfile(circuit, engine->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor"), ')
 # Index only circuit-boundary names, leaving each helper's local ports unchanged.
 s=re.sub(r'"(fased_[a-z_]+(?:\.[a-zA-Z_]+)?)"',r'modelName("\1")',s)
 s=re.sub(r'">(fased_[a-z_]+)\."',r'(">"+modelName("\1")+".")',s)
 s=re.sub(r'const llvm::StringRef (required|addedNames)\[\]',r'const std::string \1[]',s)
 s=s.replace('llvm::is_contained(addedNames, p.name.getValue())','llvm::any_of(addedNames,[&](const auto &name){return p.name==name;})')
 s=s.replace('{"id",4}','{"id",geometry.idBits}').replace('{"id", 4}','{"id", geometry.idBits}')
 s=s.replace('UIntType::get(context, 4, false)','UIntType::get(context, geometry.idBits, false)')
 s=s.replace('geometry.addrBits + 34','geometry.addrBits + 30 + geometry.idBits').replace('geometry.dataBits + geometry.dataBits / 8 + 6','geometry.dataBits + geometry.dataBits / 8 + geometry.idBits + 2')
 if stem=='WQueue':s=s.replace('if (!maxWrite || maxWrite.getInt()', 'if (!maxWrite || isa<BoolAttr>(maxWrite) || maxWrite.getValue().getBitWidth()>64 || maxWrite.getInt()')
 # Boundary checks are complete immediately before the first IR mutation.
 if stem=='AWQueue':needle='  Location loc = circuit.getLoc(); b.setInsertionPointToEnd(circuit.getBodyBlock());'
 elif stem in ['WQueue','ARQueue']:needle='  Location loc = circuit.getLoc();'
 else:needle='  b.setInsertionPointToEnd(circuit.getBodyBlock());'
 assert needle in s,stem;s=s.replace(needle,'  if(validateOnly)return success();\n'+needle,1)
 s+=f'''\nLogicalResult goldengate::{fn}(CircuitOp circuit,std::string &error) {{
  return runFASEDModelStage(circuit,error,{fn}One{',true' if stem=='ARQueue' else ''});
}}
''';p.write_text(s)
