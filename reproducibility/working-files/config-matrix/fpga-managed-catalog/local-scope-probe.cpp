#include "goldengate/FPGAManagedBridgeCatalog.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "mlir/IR/BuiltinOps.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Parser/Parser.h"
#include "llvm/Support/JSON.h"
#include "llvm/Support/raw_ostream.h"
#include <chrono>
#include <map>
using namespace mlir;
using namespace circt::firrtl;
static std::string local(Operation *op) {
  std::string s; llvm::raw_string_ostream out(s);
  op->print(out, OpPrintingFlags().useLocalScope().assumeVerified()); return s;
}
int main(int argc,char **argv) {
  if(argc!=4)return 2;
  auto start=std::chrono::steady_clock::now();
  auto progress=[&](llvm::StringRef step) {
    llvm::outs()<<step<<" seconds="<<std::chrono::duration<double>(std::chrono::steady_clock::now()-start).count()<<'\n';llvm::outs().flush();
  };
  MLIRContext ctx;ctx.loadDialect<FIRRTLDialect,circt::hw::HWDialect>();
  auto root=parseSourceFile<ModuleOp>(argv[1],&ctx);
  if(!root||failed(verify(*root)))return 3;
  progress("parsed");auto circuit=*root->getOps<CircuitOp>().begin();std::string error;
  SmallVector<goldengate::FPGAManagedBridgeSource> sources;
  if(failed(goldengate::deriveFPGAManagedBridgeSources(circuit,sources,error))){llvm::errs()<<error<<'\n';return 4;}
  progress("discovered");std::map<std::string,std::string> originals;
  for(auto m:circuit.getOps<FModuleOp>())originals[m.getName().str()]=local(m);
  progress("fingerprinted");FModuleOp engine;
  if(failed(goldengate::mapFPGAManagedBridgeSources(circuit,{},engine,error))||failed(verify(*root))){llvm::errs()<<error<<'\n';return 5;}
  progress("mapped");
  for(auto m:circuit.getOps<FModuleOp>())if(auto it=originals.find(m.getName().str());it!=originals.end()){
    if(it->second!=local(m)){llvm::errs()<<"original module changed "<<m.getName()<<'\n';return 6;}originals.erase(it);
  }
  if(!originals.empty())return 7;
  if(engine){goldengate::FPGAManagedStreamEngineParameters p;if(failed(goldengate::validateFPGAManagedStreamEngineBinding(circuit,engine,p,error))||p.sources.size()!=sources.size()){llvm::errs()<<error<<'\n';return 8;}}
  progress("validated");llvm::json::Array rows;
  for(auto s:sources)rows.push_back(llvm::json::Object{{"name",s.parameters.name},{"port",s.portName},{"depth",s.parameters.depth},{"widthBytes",s.parameters.widthBytes}});
  std::error_code ec;llvm::raw_fd_ostream json(std::string(argv[2])+".catalog.json",ec);if(ec)return 9;
  json<<llvm::json::Value(std::move(rows))<<'\n';json.close();
  if(llvm::StringRef(argv[3])=="emit"){
    llvm::raw_fd_ostream ir(std::string(argv[2])+".mapped.mlir",ec);if(ec)return 10;
    root->print(ir,OpPrintingFlags().assumeVerified());
  }
  progress("complete");return 0;
}
