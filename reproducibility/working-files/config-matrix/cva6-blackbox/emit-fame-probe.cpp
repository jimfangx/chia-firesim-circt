#include "goldengate/ExternalModuleDependencies.h"
#include "goldengate/FAMEModelGraph.h"
#include "goldengate/SimulatorRTL.h"
#include "circt/Dialect/FIRRTL/FIRParser.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Support/Timing.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"
#include <stdexcept>
using namespace mlir;
using namespace circt::firrtl;
void check(bool ok,const std::string &why){if(!ok)throw std::runtime_error(why);}
int main(int argc,char**argv){try{
 check(argc==5,"fixture.fir annotations.json contracts.json output-prefix");
 MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();
 llvm::SourceMgr mgr;
 for(unsigned i=1;i<=2;i++){auto buf=llvm::MemoryBuffer::getFile(argv[i]);check(bool(buf),"missing input");mgr.AddNewSourceBuffer(std::move(*buf),llvm::SMLoc());}
 DefaultTimingManager timer;auto timing=timer.getRootScope();FIRParserOptions opts;opts.numAnnotationFiles=1;
 auto root=importFIRFile(mgr,&ctx,timing,opts);check(bool(root)&&succeeded(verify(*root)),"invalid source fixture");
 auto c=*root->getOps<CircuitOp>().begin();std::string error;std::string prefix=argv[4];
 check(succeeded(goldengate::installExternalDependencyContracts(c,argv[3],error)),error);
 goldengate::FAMEModelGraphResult result;
 check(succeeded(goldengate::rewriteFAMEModelGraph(c,result,error,false)),error);
 check(succeeded(verify(*root)),"invalid transformed fixture");
 std::error_code ec;llvm::raw_fd_ostream ir(prefix+".mlir",ec);check(!ec,"cannot write IR");root->print(ir);ir.close();
 check(succeeded(goldengate::emitSimulatorRTL(*root,argv[1],prefix+".sv",error)),error);
 llvm::outs()<<"PASS native FAME boundary "<<result.definitions<<" definitions, "<<result.dataEndpoints<<" endpoints\n";
 return 0;
 }catch(const std::exception&e){llvm::errs()<<e.what()<<'\n';return 1;}}
