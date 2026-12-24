from pathlib import Path
import re,json,hashlib,shutil
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';base=r/'sims/firesim/sim/goldengate-circt';inputs=base/'test/Inputs/VitisShim';inputs.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=json.loads((w/'reference-build.json').read_text());cuts=json.loads((w/'boundary-cuts.json').read_text());rows={}
for label in cuts:
 p=inputs/(label+'.fir');s=(w/label/'boundary-cut.fir').read_text();s=re.sub(r' @\[[^\n]*\]','',s);p.write_text(s)
 paths=[p]
 for q in (w/label).glob('source.*'):
  if q.name.endswith(('.const.h','.const.vh')):continue
  out=inputs/(label+q.name.removeprefix('source'));shutil.copy2(q,out);paths.append(out)
 rows[label]={'source_chirrtl_sha256':cuts[label]['source_sha256'],'source_rtl_sha256':sha(w/label/'VitisShim.v'),'captured_inputs':{q.name:sha(q) for q in paths}}
proof={'scope':'Physical Vitis shim boundary. Original Chisel shim/helper bodies; FPGATop replaced with an opaque boundary to vary every bridge/memory response independently. No vendor CDC behavior is modeled.','source_sha256':source['compile']['source_sha256'],'upstream_FPGATop_revision':'9db588176c19e7252ed3027b2028bc21095f863a','harness_root_inline_hint_disabled':True,'normal_firrtl_dce_enabled':True,'boundary_normalizations':['Remove empty auto and qsfp ports.','Remove zero-length memory vector; rename singleton mem[0] to mem_0.','Resolve FPGATop abstract Reset port to the Boolean synchronizer driver.','Remove source location strings from captured FIRRTL only.'],'cases':rows}
(inputs/'provenance.json').write_text(json.dumps(proof,indent=2)+'\n')
s=(w/'shim-probe.cpp').read_text()
s=s.replace('#include "goldengate/FIRRTLModuleEquivalence.h"','#include "circt/Dialect/FIRRTL/FIRParser.h"\n#include "mlir/Support/Timing.h"\n#include "llvm/Support/SourceMgr.h"\n#include "llvm/Support/MemoryBuffer.h"')
s=s.replace('check(argc==4,"oracle-directory, production-shell, output-directory");std::filesystem::create_directories(argv[3]);','check(argc==3||argc==4,"oracle-directory, [production-shell,] output-directory");std::string output=argv[argc-1];std::filesystem::create_directories(output);')
old='auto root=parseSourceFile<ModuleOp>(std::string(argv[1])+"/"+label+"/boundary-parse.mlir",&ctx);'
new='''llvm::SourceMgr sm;auto buffer=llvm::MemoryBuffer::getFile(std::string(argv[1])+"/"+label+".fir");check(bool(buffer),"missing source fixture");sm.AddNewSourceBuffer(std::move(*buffer),llvm::SMLoc());mlir::DefaultTimingManager timer;auto timing=timer.getRootScope();FIRParserOptions options{};options.numAnnotationFiles=0;auto root=importFIRFile(sm,&ctx,timing,options);'''
assert old in s;s=s.replace(old,new).replace('std::string(argv[3])','output')
# Persistent reference checks compare all vendor module ports and exact parameters,
# plus all generated collateral against the independently emitted source files.
needle='  auto raw=c->getAttrOfType<ArrayAttr>("rawAnnotations");'
extra='''  for(auto module:c.getOps<FExtModuleOp>()) {
   auto reference=ext(oracle,module.getName());check(bool(reference),"missing source IP");check(module.getDefnameAttr()==reference.getDefnameAttr(),"IP defname differs");
   auto a=module.getPorts(),z=reference.getPorts();check(a.size()==z.size(),"IP pin count differs");for(unsigned i=0;i<a.size();++i)check(a[i].name==z[i].name&&a[i].direction==z[i].direction&&a[i].type==z[i].type,"IP pin schema differs");
   check(module.getParametersAttr()==reference.getParametersAttr(),"IP parameters differ");
  }
'''
assert needle in s;s=s.replace(needle,extra+needle)
s=s.replace('save(output+"/"+label+suffix.str(),d.getAs<StringAttr>("body").getValue());','''auto body=d.getAs<StringAttr>("body").getValue();auto reference=llvm::MemoryBuffer::getFile(std::string(argv[1])+"/"+label+suffix.str());check(bool(reference)&&(*reference)->getBuffer()==body,"source IP/platform collateral differs: "+suffix.str());save(output+"/"+label+suffix.str(),body);''')
s=s.replace(' auto production=parseSourceFile<ModuleOp>(argv[2],&ctx);',' unsigned preserved=0;if(argc==4){auto production=parseSourceFile<ModuleOp>(argv[2],&ctx);')
s=s.replace(' save(output+"/production.mlir",dump(*production));',' save(output+"/production.mlir",dump(*production));preserved=old.size();}')
s=s.replace('int64_t(old.size())','int64_t(preserved)')
s=s.replace('llvm::outs()<<"START "<<label<<" native assembly\\n";llvm::outs().flush();','').replace('llvm::outs()<<"ASSEMBLED\\n";llvm::outs().flush();','').replace('llvm::outs()<<"START interpreters\\n";llvm::outs().flush();','').replace('llvm::outs()<<"INTERPRETERS\\n";llvm::outs().flush();','')
(base/'test/Transforms/VitisShimTest.cpp').write_text('// See LICENSE for license details.\n// Physical pin oracle captured from original Scala sources; see Inputs/VitisShim/provenance.json.\n'+s)
print('Persistent reference fixture bytes',sum(p.stat().st_size for p in inputs.iterdir() if p.is_file()))
