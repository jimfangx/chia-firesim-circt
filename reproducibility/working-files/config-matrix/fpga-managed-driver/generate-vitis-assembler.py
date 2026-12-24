from pathlib import Path
import re
r=Path.cwd();base=r/'sims/firesim/sim/goldengate-circt'
producer=(r/'.local/config-matrix/fpga-managed-shell/vitis-banks-probe.cpp').read_text()
memory=(r/'.local/config-matrix/fpga-managed-shell/vitis-memory-probe.cpp').read_text()
includes=set(line for line in (producer+'\n'+memory).splitlines() if line.startswith('#include "goldengate/'))
includes.update('#include "goldengate/'+name+'.h"' for name in ['VitisSimulator','VitisShim','FPGAManagedDriverHeader','FPGAManagedTopShell','FASEDModels','HostMemoryGeometry'])
text='// See LICENSE for license details.\n// Native host composition shares the individually validated bridge/memory passes.\n'+'\n'.join(sorted(includes))+r'''
#include "mlir/IR/Builders.h"
#include "mlir/IR/Verifier.h"
#include <map>
#include <set>
using namespace mlir;using namespace circt::firrtl;
namespace {
FModuleOp find(CircuitOp c,StringRef name){for(auto m:c.getOps<FModuleOp>())if(m.getName()==name)return m;return {};}
LogicalResult assemble(CircuitOp c,StringRef target,std::string &error) {
 auto reject=[&](StringRef why){error=why.str();return failure();};
 auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");if(!raw)return reject("Vitis host assembly requires retained bridge annotations");
 std::map<std::string,unsigned> counts;
 const std::set<std::string> supported{"midas.widgets.ClockBridgeModule","midas.widgets.ResetPulseBridgeModule","midas.widgets.PeekPokeBridgeModule","midas.widgets.PrintBridgeModule","midas.models.FASEDMemoryTimingModel","firechip.goldengateimplementations.UARTBridgeModule","firechip.goldengateimplementations.TSIBridgeModule","firechip.goldengateimplementations.BlockDevBridgeModule","firechip.goldengateimplementations.TracerVBridgeModule"};
 for(auto attr:raw) {
  auto row=dyn_cast<DictionaryAttr>(attr);auto cls=row?row.getAs<StringAttr>("class"):StringAttr{};
  if(!cls)return reject("malformed Vitis bridge annotation");
  if(cls!=goldengate::AnnotationClasses::BridgeIO)continue;
  auto widget=row.getAs<StringAttr>("widgetClass");
  if(!widget||!supported.count(widget.getValue().str()))return reject("Vitis host assembly has an unimplemented retained bridge: "+(widget?widget.getValue().str():std::string("<missing class>")));
  ++counts[widget.getValue().rsplit('.').second.str()];
 }
 if(counts["ClockBridgeModule"]!=1||counts["ResetPulseBridgeModule"]!=1||counts["PeekPokeBridgeModule"]!=1)
  return reject("Vitis host assembly needs the actual default clock/reset/PeekPoke bridges");
 if(counts["BlockDevBridgeModule"]>1)return reject("Vitis multiple BlockDev hosts require native indexed mapping");
 OpBuilder b(c.getContext());
 auto select=[&](StringRef prefix,unsigned count) {
  std::string enabled="goldengate."+prefix.str()+"Enabled",number="goldengate."+prefix.str()+"Count";
  auto old=c->getAttr(enabled);auto flag=dyn_cast_or_null<BoolAttr>(old);
  if(old&&(!flag||flag.getValue()!=bool(count)))return false;
  auto oldCount=c->getAttr(number);auto integer=dyn_cast_or_null<IntegerAttr>(oldCount);
  if(oldCount&&(!integer||isa<BoolAttr>(integer)||integer.getValue().getBitWidth()>64||integer.getInt()!=count))return false;
  c->setAttr(enabled,b.getBoolAttr(count));if(count>1)c->setAttr(number,b.getI32IntegerAttr(count));return true;
 };
 if(!select("uart",counts["UARTBridgeModule"])||!select("tsi",counts["TSIBridgeModule"])||!select("blockDev",counts["BlockDevBridgeModule"]))
  return reject("Vitis bridge selection metadata differs from retained constructors");
 auto step=[&](StringRef phase,LogicalResult result){if(failed(result)){error=phase.str()+": "+error;return failure();}return success();};
 SmallVector<FModuleOp> payloads,stages,controls,printHosts;
 if(counts["PrintBridgeModule"]) {
  if(failed(step("Print payloads",goldengate::materializePrintBridgePayloads(c,payloads,error)))||
     failed(step("Print token stages",goldengate::materializePrintBridgeTokenStages(c,payloads,stages,error)))||
     failed(step("Print controls",goldengate::materializePrintBridgeControls(c,payloads,stages,controls,error)))||
     failed(step("Print unbuffered hosts",goldengate::materializeUnbufferedPrintBridgeHosts(c,controls,12,1,printHosts,error)))||
     failed(step("Print binding",goldengate::bindUnbufferedPrintBridgeHosts(c,printHosts,error))))return failure();
 }
'''
pairs=re.findall(r'  stage\("([^"]+)",goldengate::(\w+)\((.*?)\)\);',producer);names=[a[0] for a in pairs]
def emit(items):return '\n'.join(' if(failed(step("'+name+'",goldengate::'+fn+'('+args+'))))return failure();' for name,fn,args in items)+'\n'
def pick(start,end):return pairs[names.index(start):names.index(end)+1]
text+=emit(pick('clock-producer','reset-control'))
text+=' if(counts["UARTBridgeModule"]) {\n'+emit(pick('uart-serial','uart-control'))+' }\n'
text+=emit(pick('peek-poke-cycle','peek-poke-control'))
text+=r'''
 if(counts["TracerVBridgeModule"]) {
  if(failed(step("TracerV token engine",goldengate::attachTracerVTokenEngine(c,c.getName(),error)))||
     failed(step("TracerV trigger",goldengate::addTracerVTriggerConfig(c,error)))||
     failed(step("TracerV control",goldengate::mapTracerVBridgeControl(c,12,1,error))))return failure();
 }
 FModuleOp engine;goldengate::FPGAManagedBridgeOptions streamOptions;
 if(failed(step("ordinary FPGA streams",goldengate::mapFPGAManagedBridgeSources(c,streamOptions,engine,error))))return failure();
 if(!engine)return reject("Vitis host assembly without outgoing streams requires the engine-free control/header path");
 bool hasMemory;if(failed(goldengate::getHostMemoryEnabled(c,hasMemory,error)))return failure();
 if(hasMemory) {
'''
text+=emit(pick('loadmem-writer','loadmem-control'))+' }\n FModuleOp simBank;\n'+emit(pick('simulation-master-bank','simulation-master-control'))
text+=' if(counts["TSIBridgeModule"]) {\n'+emit(pick('tsi-token','tsi-control'))+' }\n'
text+=' if(counts["BlockDevBridgeModule"]) {\n'+emit(pick('blockdev-token','blockdev-response-scheduler'))+' }\n'
text+=' if(counts["FASEDMemoryTimingModel"]) {\n'+emit(pick('fased-token','fased-control'))+' }\n'
text+=r'''
 SmallVector<goldengate::ControlMMIOWidget> widgets;SmallVector<goldengate::ControlMMIORegion> regions;
 if(failed(step("control allocation",goldengate::allocateFPGAManagedControlMMIORegions(c,engine,12,widgets,regions,error))))return failure();
 FModuleOp router,control;
 if(failed(step("control router",goldengate::materializeFPGAManagedControlRouter(c,{},regions,router,error))))return failure();
 const std::map<std::string,std::string> roots{{"FPGAManagedStreamEngine","fpga_stream_ctrl"},{"SimulationMaster","simulationMaster_ctrl"},{"ClockBridgeModule","clockBridge_ctrl"},{"ResetPulseBridgeModule","resetBridge_ctrl"},{"PeekPokeBridgeModule","peekPokeBridge_ctrl"},{"UARTBridgeModule","uartBridge_ctrl"},{"TSIBridgeModule","tsiBridge_ctrl"},{"BlockDevBridgeModule","blockdevBridge_ctrl"},{"FASEDMemoryTimingModel","fasedBridge_ctrl"},{"LoadMemWidget","loadmem_ctrl"},{"TracerVBridgeModule","tracerv_ctrl"}};
 std::map<std::string,std::string> printPorts;
 if(!printHosts.empty()) {
  auto owner=find(c,"GGPrintBridgeHostWrapper");auto bindings=owner?owner->getAttrOfType<ArrayAttr>("goldengate.printHostBindings"):ArrayAttr{};
  if(!bindings)return reject("Vitis Print control registry is missing");
  for(auto attr:bindings){auto row=dyn_cast<DictionaryAttr>(attr);auto name=row?row.getAs<StringAttr>("widgetName"):StringAttr{},port=row?row.getAs<StringAttr>("controlPort"):StringAttr{};if(!name||!port||!printPorts.emplace(name.getValue().str(),port.getValue().str()).second)return reject("Vitis Print control registry is ambiguous");}
 }
 SmallVector<goldengate::ControlWidgetPort> selected;
 for(auto widget:widgets) {
  auto [cls,index]=widget.name.rsplit('_');unsigned ordinal;if(index.getAsInteger(10,ordinal))return reject("Vitis control widget has no source ordinal");
  if(cls=="PrintBridgeModule"){auto it=printPorts.find(widget.name.str());if(it==printPorts.end())return reject("Vitis Print widget has no control port");selected.push_back({widget.name.str(),it->second});}
  else {auto it=roots.find(cls.str());if(it==roots.end())return reject("Vitis widget has no native control route: "+widget.name.str());selected.push_back({widget.name.str(),it->second+(ordinal?"_"+std::to_string(ordinal):"")});}
 }
 if(failed(step("complete control binding",goldengate::attachFPGAManagedControlRouter(c,router,selected,{},control,error))))return failure();
 if(hasMemory) {
'''
memoryPairs=re.findall(r' step\("([^"]+)",goldengate::(\w+)\((.*?)\)\);',memory)[:10];assert len(memoryPairs)==10
text+=emit(memoryPairs)+' }\n'+r'''
 if(failed(step("complete driver publication",goldengate::prepareFPGAManagedDriverHeaders(c,c.getName(),control,engine,target,error)))||
    failed(step("ordinary FPGA top shell",goldengate::attachFPGAManagedTopShell(c,c.getName(),control,engine,error)))||
    failed(step("physical Vitis shim",goldengate::assembleVitisShim(c,error))))return failure();
 return success();
}
} // namespace
LogicalResult goldengate::assembleVitisSimulator(CircuitOp c,StringRef target,std::string &error) {
 if(!c||target.empty()||target.contains('\0')){error="Vitis simulator needs an active circuit and original target name";return failure();}
 OwningOpRef<CircuitOp> staged(cast<CircuitOp>(c->clone()));
 if(failed(assemble(*staged,target,error)))return failure();
 if(failed(verify(*staged))){error="complete Vitis simulator failed FIRRTL verification";return failure();}
 c->setAttrs(staged->getOperation()->getAttrDictionary());c->getRegion(0).takeBody(staged->getOperation()->getRegion(0));return success();
}
'''
assert '\x00' not in text
(base/'lib/Transforms/VitisSimulator.cpp').write_text(text)
print('Native Vitis assembler:',len(pairs),'reference host stages;',len(memoryPairs),'memory stages.')
