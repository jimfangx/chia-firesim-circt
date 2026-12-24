from pathlib import Path
import re
base=Path('sims/firesim/sim/goldengate-circt')
items=[('RequestLimits','ReadAdmission'),('LatencyRegisters','RequestLimits'),('FunctionalModelRegister','LatencyRegisters'),('ResponseErrors','FunctionalModelRegister'),('Statistics','ResponseErrors'),('Histograms','Statistics')]
for stem,prior in items:
 p=base/f'lib/Transforms/FASED{stem}.cpp';s=p.read_text();s=s.replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDBankStage.h"')
 # Legacy materializers remain unchanged; stage context only enters attachment.
 start=s.index('LogicalResult attachment');end=s.index('} // namespace',start)
 boundary=s[start:end]
 boundary=boundary.replace('CircuitOp circuit,','CircuitOp circuit,const goldengate::FASEDModelStage &stage,',1)
 boundary=boundary.replace('  auto reject', '  auto modelName=[&](llvm::StringRef name){return stage.name(name);};\n  auto reject',1) if stem!='Statistics' else boundary.replace('  auto geometry = goldengate::getFASEDGeometry(circuit);','  auto modelName=[&](llvm::StringRef name){return stage.name(name);};\n  auto geometry = stage.geometry(circuit);')
 boundary=re.sub(r'  for\(auto module:circuit.getOps<FModuleOp>\(\)\)if\(module.getName\(\).starts_with\("GGFASEDReadAdmission_"\)\) {\n    error="multiple FASED request-limit MMIO attachments are unsupported";return failure\(\);\n  }\n','',boundary)
 boundary=re.sub(r'if\s*\(circuit.getName\(\)\s*!=\s*"GGFASED'+prior+r'Wrapper"\s*&&\s*circuit.getName\(\)\s*!=\s*"GGSelectedPrintFASED'+prior+r'Wrapper"\)', 'if(!stage.accepts(circuit))',boundary)
 boundary=boundary.replace('wrapperName(circuit)','stage.wrapper')
 boundary=re.sub(r'"(fased_[A-Za-z0-9_]+|GGFASEDTokenEngine|GGFASEDResponseReleaser)"',lambda m:'modelName("'+m[1]+'")',boundary)
 boundary=boundary.replace('p.name==controlName','p.name==modelName(controlName)').replace('port.name == controlName','port.name == modelName(controlName)')
 boundary=boundary.replace('flight.getValue().getBitWidth() > 64','isa<BoolAttr>(flight) || flight.getValue().getBitWidth() > 64')
 boundary=boundary.replace('getFASEDRequestLimitProfile(circuit, limit, width, error)','getFASEDRequestLimitProfile(circuit, goldengate::getFASEDStageConstructor(circuit,stage), limit, width, error)')
 boundary=boundary.replace('const llvm::StringRef names[]{','const std::string names[]{').replace('const llvm::StringRef required[]{','const std::string required[]{')
 if stem=='ResponseErrors':boundary=boundary.replace('  auto key = engine ? engine->getAttrOfType<DictionaryAttr>("goldengate.bridgeConstructor") : DictionaryAttr();','  auto key = goldengate::getFASEDStageConstructor(circuit,stage);\n  auto geometry=goldengate::getFASEDGeometryFromConstructor(key);\n  if(!goldengate::validFASEDGeometry(geometry))return reject("invalid FASED response-error geometry");')
 boundary=boundary.replace('{"id",4}','{"id",geometry.idBits}').replace('{"strb",8}','{"strb",geometry.dataBits/8}').replace('{"data",64}','{"data",geometry.dataBits}')
 if stem=='Statistics':
  boundary=boundary.replace('constexpr llvm::StringLiteral observationName = modelName("fased_accepted_r_fire");','const std::string observationName = modelName("fased_accepted_r_fire");')
  a=boundary.index('  const llvm::StringRef hierarchy[]');z=boundary.index('  InstanceOp releaser;',a)
  boundary=boundary[:a]+'''  SmallVector<FModuleOp> modules;SmallVector<InstanceOp> chain;
  if(failed(goldengate::getFASEDResponsePath(circuit,stage.modelWrapper("FASEDResponseReleaserWrapper"),observationName,modules,chain,error)))return failure();
  for(auto m:modules)for(auto p:m.getPorts())if(p.name==modelName(controlName))return reject("FASED statistics MCR boundary already exists");
'''+boundary[z:]
 s=s[:start]+boundary+s[end:]
 # Internal attachment builder consumes selected context/bank. Its preflight
 # permits an isolated staged bank; the public split API checks ownership.
 a=s.index(f'LogicalResult goldengate::attachFASED{stem}(');z=s.index(f'LogicalResult goldengate::addFASED{stem}(',a)
 attach=s[a:z];attach=re.sub(rf'LogicalResult goldengate::attachFASED{stem}\(CircuitOp circuit,\s*FModuleOp bank, std::string &error\) {{',f'static LogicalResult attachFASED{stem}One(CircuitOp circuit,\n    FModuleOp bank,const goldengate::FASEDModelStage &stage,std::string &error) {{\n  auto modelName=[&](llvm::StringRef name){{return stage.name(name);}};',attach)
 attach=attach.replace('attachmentTop(circuit, inner, indices, error)','attachmentTop(circuit,stage,inner,indices,error)').replace('attachmentBoundary(circuit, inner, indices, error)','attachmentBoundary(circuit,stage,inner,indices,error)').replace('attachmentBoundary(circuit, boundary, error)','attachmentBoundary(circuit,stage,boundary,error)')
 attach=attach.replace('bank->getParentOp() != circuit.getOperation()','(bank->getParentOp()!=circuit.getOperation() && !stage.validateOnly)').replace('bank->getParentOp()!=circuit.getOperation()','(bank->getParentOp()!=circuit.getOperation() && !stage.validateOnly)')
 attach=attach.replace('bank.getName() != bankName','bank.getName() != modelName(bankName)').replace('bank.getName()!=bankName','bank.getName()!=modelName(bankName)').replace('i.getModuleName()==bankName','i.getModuleName()==bank.getName()')
 attach=attach.replace('wrapperName(circuit)','llvm::StringRef(stage.wrapper)').replace('b.getStringAttr(controlName)','b.getStringAttr(modelName(controlName))')
 attach=attach.replace('getFASEDRequestLimitProfile(circuit, limit, width, error)','getFASEDRequestLimitProfile(circuit, goldengate::getFASEDStageConstructor(circuit,stage), limit, width, error)')
 attach=attach.replace('constexpr llvm::StringLiteral observationName = "fased_accepted_r_fire";','const std::string observationName = modelName("fased_accepted_r_fire");')
 marker='  // All validation precedes mutations.' if stem=='Statistics' else '  b.setInsertionPointToEnd(circuit.getBodyBlock());'
 ix=attach.index(marker);attach=attach[:ix]+'  if(stage.validateOnly)return success();\n'+attach[ix:]
 s=s[:a]+attach+s[z:]
 # Replace combined/split public dispatch; no implementation is duplicated.
 a=s.index(f'LogicalResult goldengate::addFASED{stem}(')
 s=s[:a]+f'''LogicalResult goldengate::attachFASED{stem}(CircuitOp circuit,FModuleOp bank,std::string &error) {{
  return runFASEDBankStage(circuit,bank,bankName,"FASED{prior}Wrapper","FASED{stem}Wrapper",attachFASED{stem}One,error);
}}
LogicalResult goldengate::addFASED{stem}(CircuitOp circuit,std::string &error) {{
  return runFASEDBankStage(circuit,FModuleOp(),bankName,"FASED{prior}Wrapper","FASED{stem}Wrapper",attachFASED{stem}One,error,materializeFASED{stem});
}}
'''
 # Old wrapperName helper is no longer consulted.
 s=re.sub(r'(?:llvm::)?StringRef wrapperName\(CircuitOp circuit\) {.*?\n}\n','',s,flags=re.S)
 p.write_text(s)
