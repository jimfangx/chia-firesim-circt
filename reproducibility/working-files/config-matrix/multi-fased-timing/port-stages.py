from pathlib import Path
import re
base=Path('sims/firesim/sim/goldengate-circt')
items=[('TimingCycle','add','ResponseReleaser'),('ReadLatency','add','TimingCycle'),('WriteLatency','add','ReadLatency'),('TimingAWQueue','add','WriteLatency'),('WritePairing','add','TimingAWQueue'),('WriteRetirement','bind','WritePairing'),('WriteAdmission','bind','WriteRetirement'),('ReadAdmission','bind','WriteAdmission')]
for stem,verb,prior in items:
 p=base/f'lib/Transforms/FASED{stem}.cpp';s=p.read_text();s=s.replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDModelStage.h"')
 pattern=rf'LogicalResult goldengate::{verb}FASED{stem}\(CircuitOp circuit,\s*std::string &error\) {{'
 start=f'''static LogicalResult {verb}FASED{stem}One(CircuitOp circuit,unsigned modelIndex,unsigned modelCount,
    bool selectedModel,bool validateOnly,std::string &error) {{
  using namespace goldengate;
  FASEDModelStage stage(modelIndex,modelCount,selectedModel,validateOnly,"FASED{prior}Wrapper","FASED{stem}Wrapper");
  llvm::StringRef wrapperName=stage.wrapper;
  auto modelName=[&](llvm::StringRef base){{return stage.name(base);}};'''
 s,n=re.subn(pattern,lambda m:start,s);assert n==1,(stem,'function')
 s=re.sub(r'  for\(auto module:circuit.getOps<FModuleOp>\(\)\)if\(module.getName\(\).starts_with\("GGFASEDResponseReleaser_"\)\) {\n    error="multiple FASED timing pipelines are unsupported";return failure\(\);\n  }\n','',s)
 s=s.replace('goldengate::getFASEDGeometry(circuit)','stage.geometry(circuit)')
 s=re.sub(r'  (?:const )?bool (?:isSelectedPrint|selectedPrint|selected)\s*=\s*\n?\s*circuit.getName\(\) == "GGSelectedPrintFASED'+prior+r'Wrapper";\n','',s)
 s=re.sub(r'  (?:const )?llvm::StringRef wrapperName = (?:isSelectedPrint|selectedPrint|selected)\s*\n?\s*\? "GGSelectedPrintFASED'+stem+r'Wrapper"\s*\n?\s*: "GGFASED'+stem+r'Wrapper";\n','',s)
 s=s.replace(f'!isSelectedPrint && circuit.getName() != "GGFASED{prior}Wrapper"','!stage.accepts(circuit)').replace(f'!selectedPrint && circuit.getName() != "GGFASED{prior}Wrapper"','!stage.accepts(circuit)').replace(f'!selected && circuit.getName() != "GGFASED{prior}Wrapper"','!stage.accepts(circuit)').replace(f'(circuit.getName() != "GGFASED{prior}Wrapper" && !selectedPrint)','!stage.accepts(circuit)')
 s=re.sub(r'constexpr llvm::StringLiteral (helperName|observationName) = "([^"]+)";',lambda m:'const std::string '+m[1]+' = modelName("'+m[2]+'");',s)
 # All model boundary and selected helper literals; leave diagnostics/field names intact.
 s=re.sub(r'(?<!modelName\()"(fased_[A-Za-z0-9_]+|GGFASEDTokenEngine|GGFASEDResponseReleaser|GGFASEDReadAdmission)"',lambda m:'modelName("'+m[1]+'")',s)
 s=s.replace('const llvm::StringRef names[]{"hostClock"','const std::string names[]{"hostClock"').replace('const llvm::StringRef addedNames[]{','const std::string addedNames[]{')
 # Added-name list was rewritten elementwise; timer names are handled below.
 s=s.replace('ArrayRef<llvm::StringRef>(addedNames)','ArrayRef<std::string>(addedNames)')
 s=s.replace('a && a.getInt() == w','a && !isa<BoolAttr>(a) && a.getValue().getBitWidth()<=64 && a.getInt() == w')
 s=s.replace('!has("dataBits", 64)','!has("dataBits", geometry.dataBits)').replace('!has("idBits", 4)','!has("idBits", geometry.idBits)')
 s=s.replace('getFASEDRequestLimitProfile(circuit, depth,','getFASEDRequestLimitProfile(circuit, key, depth,').replace('getFASEDRequestLimitProfile(circuit, limit,','getFASEDRequestLimitProfile(circuit, key, limit,')
 # No retained constructor variable in admission/retirement: fetch explicit engine.
 if stem in ['WriteAdmission','ReadAdmission','WriteRetirement']:
  at='  auto reject ='
  ix=s.index(at)
  s=s[:ix]+'''  DictionaryAttr key;
  for(auto m:circuit.getOps<FModuleOp>())if(m.getName()==modelName("GGFASEDTokenEngine"))
    key=m->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor");
  if(!key){error="FASED timing requires the selected model constructor";return failure();}
'''+s[ix:]
  if stem=='WriteRetirement':
   s=s.replace('  DictionaryAttr key;','  auto geometry=stage.geometry(circuit);\n  if(!validFASEDGeometry(geometry)){error="invalid FASED target geometry";return failure();}\n  DictionaryAttr key;')
 s=s.replace('{"id",4}','{"id",geometry.idBits}').replace('{"strb",8}','{"strb",geometry.dataBits/8}').replace('{"data",64}','{"data",geometry.dataBits}').replace('uint(4)}, {b.getStringAttr("resp")','uint(geometry.idBits)}, {b.getStringAttr("resp")')
 if stem in ['ReadLatency','WriteLatency','TimingAWQueue']:
  if stem=='ReadLatency':
   s=s.replace('uint(76)','uint(72+geometry.idBits)').replace('packed,75,12','packed,71+geometry.idBits,8+geometry.idBits').replace('packed,11,8','packed,7+geometry.idBits,8')
  elif stem=='WriteLatency':
   s=s.replace('uint(68)','uint(64+geometry.idBits)').replace('packed,67,4','packed,63+geometry.idBits,geometry.idBits').replace('packed,3,0','packed,geometry.idBits-1,0')
  else:s=s.replace('depth,uint(4)','depth,uint(geometry.idBits)')
 if stem in ['WriteRetirement','ReadAdmission']:
  a=s.index('  const llvm::StringRef names[]{');z=s.index('  auto *ctx',a) if stem=='WriteRetirement' else s.index('  unsigned limit, countWidth;',a)
  s=s[:a]+'''  SmallVector<FModuleOp> modules;
  SmallVector<InstanceOp> chain;
  for(auto m:circuit.getOps<FModuleLike>())if(m.getModuleName()==wrapperName)
    return reject("FASED timing wrapper already exists");
  if(failed(getFASEDResponsePath(circuit,stage.modelWrapper("FASEDResponseReleaserWrapper"),
      observationName,modules,chain,error)))return failure();
'''+s[z:]
 # Mutation barrier after all validation and before operations. For admission read first mutation is append ports.
 if stem in ['WriteRetirement','ReadAdmission']:
  marker='  // Append'
 elif stem=='WriteAdmission':marker='  b.setInsertionPointToEnd(circuit.getBodyBlock());'
 else:marker='  b.setInsertionPointToEnd(circuit.getBodyBlock());'
 ix=s.index(marker);s=s[:ix]+'  if(validateOnly)return success();\n'+s[ix:]
 s+=f'''\nLogicalResult goldengate::{verb}FASED{stem}(CircuitOp circuit,std::string &error) {{
  return runFASEDModelStage(circuit,error,{verb}FASED{stem}One);
}}
'''
 p.write_text(s)
