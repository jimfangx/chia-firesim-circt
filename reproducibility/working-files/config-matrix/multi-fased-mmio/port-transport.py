from pathlib import Path
import re
base=Path('sims/firesim/sim/goldengate-circt')
p=base/'lib/Transforms/FASEDMMIOBank.cpp';s=p.read_text().replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDBankStage.h"\n#include "goldengate/FASEDControlBanks.h"');s=s.replace('LogicalResult goldengate::addFASEDMMIOBank(CircuitOp circuit, std::string &error) {','''static LogicalResult addFASEDMMIOBankOne(CircuitOp circuit,unsigned index,unsigned count,bool selected,bool validateOnly,std::string &error) {
  using namespace goldengate;
  FASEDModelStage stage(index,count,selected,validateOnly,"FASEDHistogramsWrapper","FASEDMMIOWrapper");
  auto modelName=[&](llvm::StringRef name){return stage.name(name);};
  llvm::StringRef wrapperName=stage.wrapper;''')
s=re.sub(r'  const bool selected =.*?\n  const llvm::StringRef wrapperName =.*?;\n','',s)
s=s.replace('constexpr llvm::StringLiteral controlName="fasedBridge_mcr";','const std::string controlName=modelName("fasedBridge_mcr");').replace('!selected && circuit.getName()!="GGFASEDHistogramsWrapper"','!stage.accepts(circuit)')
s=s.replace('const llvm::StringRef modules[]{','const std::string moduleNames[]{').replace('const llvm::StringRef fragments[]{','const std::string fragments[]{')
s=re.sub(r'"(GGFASED(?:LatencyRegisters|RequestLimits|Histograms|Statistics|FunctionalModelRegister|ResponseErrors)|fased_[a-z_]+|GGFASEDTokenEngine)"',lambda m:'modelName("'+m[1]+'")',s)
s=s.replace('modules[j]','moduleNames[j]');s=s.replace('ControlMMIOWidget registry;','''SmallVector<llvm::StringRef> modules;for(auto &name:moduleNames)modules.push_back(name);
  for(auto bank:banks)if(!bank || failed(validateFASEDControlBankIdentity(circuit,bank.getName(),index,count,error)))return reject("FASED aggregate bank identity differs");
  ControlMMIOWidget registry;''')
s=s.replace('"FASEDMemoryTimingModel_0",modules,registry,error','"FASEDMemoryTimingModel_"+std::to_string(index),modules,registry,error');s=s.replace('!flight || flight.getValue()','!flight || isa<BoolAttr>(flight) || flight.getValue()');s=s.replace('controlName.str()','controlName')
# Registry validation bounds the offsets before casts. Preserve its full layout.
ix=s.index('  b.setInsertionPointToEnd(circuit.getBodyBlock());');s=s[:ix]+'  if(validateOnly)return success();\n'+s[ix:]
s+='''\nLogicalResult goldengate::addFASEDMMIOBank(CircuitOp circuit,std::string &error) {
 return runFASEDModelStage(circuit,error,addFASEDMMIOBankOne);
}
''';p.write_text(s)
# Adapter creation shares exactly the MCRFile builder used by other bridges.
p=base/'lib/Transforms/ClockBridgeControl.cpp';s=p.read_text();s=s.replace('#include "goldengate/ClockBridgeControl.h"','#include "goldengate/ClockBridgeControl.h"\n#include "goldengate/FASEDModelStage.h"');a=s.index('LogicalResult goldengate::mapFASEDBridgeControl(');z=s.index('\n// Requires:',a)
s=s[:a]+'''LogicalResult goldengate::mapFASEDBridgeControl(CircuitOp circuit,
    unsigned addressBits,unsigned idBits,std::string &error) {
 return runFASEDModelStage(circuit,error,[&](CircuitOp c,unsigned index,unsigned count,bool selected,bool validateOnly,std::string &e){
  FASEDModelStage stage(index,count,selected,validateOnly,"FASEDMMIOWrapper","FASEDBridgeControlWrapper");
  if(!stage.accepts(c)){e="FASED MCRFile needs the active MMIO wrapper";return failure();}
  auto source=stage.modelWrapper("FASEDMMIOWrapper");ControlMMIOWidget registry;
  const llvm::StringRef modules[]{source};
  if(failed(deriveControlMMIORegistry(c,"FASEDMemoryTimingModel_"+std::to_string(index),modules,registry,e)))return failure();
  if(registry.registerCount>std::numeric_limits<unsigned>::max()){e="FASED register count exceeds supported MCR lane count";return failure();}
  return mapBridgeControl(c,addressBits,idBits,static_cast<unsigned>(registry.registerCount),c.getName(),stage.wrapper,
      stage.name("GGFASEDMCRFile"),stage.name("fasedBridge_mcr"),stage.name("fasedBridge_ctrl"),e,{},FModuleOp(),validateOnly);
 });
}
'''+s[z:];p.write_text(s)
# Catalog binding selects each independent allocated region, not ordinal zero.
p=base/'lib/Transforms/SimulationMasterControl.cpp';s=p.read_text().replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDModelStage.h"');a=s.index('LogicalResult goldengate::bindFASEDBridgeControl(');z=s.index('\n// Requires:',a)
s=s[:a]+'''LogicalResult goldengate::bindFASEDBridgeControl(CircuitOp circuit,std::string &error) {
 return runFASEDModelStage(circuit,error,[&](CircuitOp c,unsigned index,unsigned count,bool selected,bool validateOnly,std::string &e){
  FASEDModelStage stage(index,count,selected,validateOnly,"FASEDBridgeControlWrapper","FASEDBridgeBoundWrapper");
  if(!stage.accepts(c)){e="FASED control binding needs its MCRFile wrapper";return failure();}
  auto port=stage.name("fasedBridge_ctrl"),catalog="FASEDMemoryTimingModel_"+std::to_string(index),attr=stage.name("goldengate.fasedSlave");
  return bindWidgetControl(c,{c.getName(),stage.wrapper,port,catalog,attr},e,validateOnly);
 });
}
'''+s[z:];p.write_text(s)
