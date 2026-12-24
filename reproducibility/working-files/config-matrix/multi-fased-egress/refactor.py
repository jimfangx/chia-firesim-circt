from pathlib import Path
import hashlib,json,re
root=Path.cwd();cpp=root/'sims/firesim/sim/goldengate-circt';w=root/'.local/config-matrix/multi-fased-egress';old=json.loads((root/'.local/config-matrix/multi-fased-ingress/compiler.json').read_text());(w/'before-compiler.json').write_text(json.dumps(old,indent=2)+'\n')
files=['lib/Transforms/FASEDReadBuffer.cpp','lib/Transforms/FASEDReadScheduler.cpp','lib/Transforms/FASEDWriteEgress.cpp','lib/Transforms/FASEDResponseReleaser.cpp','include/goldengate/FASEDGeometry.h','include/goldengate/FASEDReadTranslation.h','lib/Transforms/FASEDTimingCycle.cpp'];original={}
for name in files:
 p=cpp/name;q=w/'original'/name;q.parent.mkdir(parents=True,exist_ok=True);assert not q.exists();q.write_bytes(p.read_bytes());original[name]=hashlib.sha256(p.read_bytes()).hexdigest()
(w/'before-sources.json').write_text(json.dumps(original,indent=2)+'\n')
p=cpp/'include/goldengate/FASEDGeometry.h';s=p.read_text().replace('inline unsigned getFASEDEffectiveCapacity(circt::firrtl::CircuitOp circuit) {','inline unsigned getFASEDEffectiveCapacity(circt::firrtl::CircuitOp circuit,\n                                         const FASEDGeometry &geometry) {').replace('std::min<uint64_t>(getFASEDGeometry(circuit).maxFlight,','std::min<uint64_t>(geometry.maxFlight,');at=s.index('inline bool needsFASEDReadTranslation');s=s[:at]+'''inline unsigned getFASEDEffectiveCapacity(circt::firrtl::CircuitOp circuit) {
  return getFASEDEffectiveCapacity(circuit, getFASEDGeometry(circuit));
}
'''+s[at:];s=s.replace('uint64_t(g.idReuse) * 16 * g.readBeats * g.dataBits','uint64_t(g.idReuse) * (uint64_t(1) << g.idBits) * g.readBeats * g.dataBits');p.write_text(s)
p=cpp/'include/goldengate/FASEDReadTranslation.h';s=p.read_text().replace('mlir::MLIRContext *ctx, unsigned capacity)', 'mlir::MLIRContext *ctx, unsigned capacity, unsigned idBits = 4)').replace('field("vId", 4)','field("vId", idBits)');p.write_text(s)
stages=[('ReadBuffer','IngressIssue','ReadBuffer'),('ReadScheduler','ReadBuffer','ReadScheduler'),('WriteEgress','ReadScheduler','WriteEgress'),('ResponseReleaser','WriteEgress','ResponseReleaser')]
for stem,before,after in stages:
 p=cpp/f'lib/Transforms/FASED{stem}.cpp';s=p.read_text();start=s.index(f'LogicalResult goldengate::addFASED{stem}(');body=s[start:]
 body=re.sub(r'LogicalResult goldengate::addFASED'+stem+r'\(CircuitOp circuit,\s*std::string &error\) \{',f'static LogicalResult addFASED{stem}One(CircuitOp circuit,unsigned modelIndex,unsigned modelCount,\n    bool selected,bool validateOnly,std::string &error) {{\n  using namespace goldengate;\n  FASEDModelStage stage(modelIndex,modelCount,selected,validateOnly,"FASED{before}Wrapper","FASED{after}Wrapper");\n  llvm::StringRef wrapperName=stage.wrapper;\n  auto modelName=[&](llvm::StringRef base){{return stage.name(base);}};',body,count=1)
 body=re.sub(r'  for\(auto module:circuit.getOps<FModuleOp>\(\)\)if\(module.getName\(\).starts_with\("GGFASEDIngressIssue_"\)\) \{.*?\n  \}\n','',body,count=1,flags=re.S)
 body=re.sub(r'  (?:const )?bool (?:selected|isSelectedPrint) = circuit.getName\(\) == "[^"]+";\n','',body)
 body=re.sub(r'  llvm::StringRef wrapperName = .*?;\n','',body,count=1,flags=re.S)
 body=re.sub(r'  constexpr llvm::StringLiteral helperName = "([^"]+)";',r'  const std::string helperName=modelName("\1");',body)
 body=re.sub(r'  if \(!(?:selected|isSelectedPrint) && circuit.getName\(\) != "[^"]+"\)', '  if (!stage.accepts(circuit))',body,count=1)
 body=body.replace('goldengate::getFASEDGeometry(circuit)','stage.geometry(circuit)').replace('getFASEDGeometry(circuit)','stage.geometry(circuit)').replace('getFASEDEffectiveCapacity(circuit)','getFASEDEffectiveCapacity(circuit,geometry)')
 # Index complete queue symbols after their dimensions have been added.
 body=body.replace('std::string queueName = "GGFASEDReadBuffer" + std::to_string(queues) + "x" + std::to_string(entries);','std::string queueName = modelName("GGFASEDReadBuffer" + std::to_string(queues) + "x" + std::to_string(entries));')
 def literal(m):
  val=m[1]
  if val.startswith('fased_'):return 'modelName("'+val+'")'
  if '>fased_' in val:
   parts=re.split(r'(fased_[A-Za-z0-9_.]+)',val)
   return '('+'+'.join('modelName("'+x+'")' if x.startswith('fased_') else '"'+x+'"' for x in parts if x)+')'
  if val in ['GGFASEDTokenEngine','GGFASEDReadIDTranslation']:return 'modelName("'+val+'")'
  return m[0]
 # Avoid wrapping an already explicit modelName call.
 body=re.sub(r'"([^"\n]*)"',literal,body).replace('modelName(modelName(', 'modelName(')
 # No modelName(fased_...) calls existed before this pass except symbol names.
 body=body.replace('uint(4)','uint(geometry.idBits)').replace('{"id", 4}','{"id", geometry.idBits}').replace('{"id",4}','{"id",geometry.idBits}')
 body=body.replace('has(widths, "idBits", 4)','has(widths, "idBits", geometry.idBits)')
 body=body.replace('getFASEDReadTranslationType(ctx,capacity)','getFASEDReadTranslationType(ctx,capacity,geometry.idBits)')
 body=body.replace('const llvm::StringRef names[]','const std::string names[]')
 if stem=='ReadBuffer':
  body=body.replace('translated ? capacity : 16','translated ? capacity : (1u << geometry.idBits)').replace('llvm::Log2_64_Ceil(capacity) : 4','llvm::Log2_64_Ceil(capacity) : geometry.idBits')
  body=body.replace('           memoryDepth = queues * entries;', '           unusedMemoryDepthWidth = 0;\n  uint64_t memoryDepth = uint64_t(queues) * entries;').replace(',\n           unusedMemoryDepthWidth = 0;', ';')
  body=body.replace('if(translated)translation=createReadTranslation(circuit,capacity);','if(validateOnly)return success();\n  if(translated)translation=createReadTranslation(circuit,capacity,geometry.idBits,modelName("GGFASEDReadIDTranslation"));')
  prefix=s[:start].replace('createReadTranslation(CircuitOp circuit, unsigned capacity)', 'createReadTranslation(CircuitOp circuit, unsigned capacity, unsigned idBits, StringRef helperName)')
  prefix=prefix.replace('uint(4)','uint(idBits)').replace('reg(4,','reg(idBits,').replace('b.getStringAttr("GGFASEDReadIDTranslation")','b.getStringAttr(helperName)').replace('getFASEDReadTranslationType(ctx,capacity)','getFASEDReadTranslationType(ctx,capacity,idBits)')
 else:
  prefix=s[:start];point=body.index('  b.setInsertionPointToEnd(circuit.getBodyBlock());');body=body[:point]+'  if(validateOnly)return success();\n'+body[point:]
 if stem=='ReadScheduler':body=body.replace('llvm::Log2_64_Ceil(capacity):4','llvm::Log2_64_Ceil(capacity):geometry.idBits')
 if stem=='WriteEgress':
  body=body.replace('i<16','i<(1u << geometry.idBits)').replace('constant(4,i)','constant(geometry.idBits,i)')
 if stem=='ResponseReleaser':
  body=body.replace('has("dataBits", 64)','has("dataBits", geometry.dataBits)').replace('has("idBits", 4)','has("idBits", geometry.idBits)')
  body=body.replace('a && a.getInt() == w','a && !isa<BoolAttr>(a) && a.getValue().getBitWidth()<=64 && a.getInt() == w')
  body=body.replace('{"strb",8}','{"strb",geometry.dataBits/8}').replace('{"data",64}','{"data",geometry.dataBits}')
 body=body.replace('a && a.getValue().getBitWidth()', 'a && !isa<BoolAttr>(a) && a.getValue().getBitWidth()').replace('a&&a.getValue().getBitWidth()', 'a&&!isa<BoolAttr>(a)&&a.getValue().getBitWidth()')
 public=f'\nLogicalResult goldengate::addFASED{stem}(CircuitOp circuit,std::string &error) {{\n  return runFASEDModelStage(circuit,error,addFASED{stem}One);\n}}\n'
 s=prefix+body+public;s=s.replace('#include "mlir/IR/Builders.h"','#include "mlir/IR/Builders.h"\n#include "goldengate/FASEDModelStage.h"');p.write_text(s)
p=cpp/'lib/Transforms/FASEDTimingCycle.cpp';s=p.read_text();at=s.index('  auto geometry =');s=s[:at]+'''  for(auto module:circuit.getOps<FModuleOp>())if(module.getName().starts_with("GGFASEDResponseReleaser_")) {
    error="multiple FASED timing pipelines are unsupported";return failure();
  }
'''+s[at:];p.write_text(s)
