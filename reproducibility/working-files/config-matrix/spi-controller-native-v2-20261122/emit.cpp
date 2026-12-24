#include "circt/Dialect/FIRRTL/CHIRRTLDialect.h"
#include "circt/Dialect/FIRRTL/FIRRTLOps.h"
#include "circt/Dialect/HW/HWDialect.h"
#include "circt/Dialect/FIRRTL/FIRParser.h"
#include "goldengate/FAMEModelGraph.h"
#include "goldengate/LowerTypes.h"
#include "goldengate/SimulatorRTL.h"
#include "mlir/IR/Verifier.h"
#include "mlir/Support/Timing.h"
#include "llvm/Support/MemoryBuffer.h"
#include "llvm/Support/SourceMgr.h"
#include "llvm/Support/raw_ostream.h"

int main(int argc, char **argv) {
  if (argc != 4) return 2;
  llvm::SourceMgr sources;
  for (unsigned i = 1; i <= 2; ++i) {
    auto buffer = llvm::MemoryBuffer::getFile(argv[i]);
    if (!buffer) return 3;
    sources.AddNewSourceBuffer(std::move(*buffer), llvm::SMLoc());
  }
  mlir::DialectRegistry registry;
  registry.insert<circt::firrtl::FIRRTLDialect, circt::chirrtl::CHIRRTLDialect, circt::hw::HWDialect>();
  mlir::MLIRContext context(registry);
  mlir::DefaultTimingManager timer;
  auto scope = timer.getRootScope();
  circt::firrtl::FIRParserOptions options;
  options.numAnnotationFiles = 1;
  auto module = circt::firrtl::importFIRFile(sources, &context, scope, options);
  if (!module || failed(mlir::verify(*module))) return 4;
  auto circuit = *module->getOps<circt::firrtl::CircuitOp>().begin();
  std::string error;
  if (failed(goldengate::normalizeFAMEInput(*module, circuit, error))) {
    llvm::errs() << error << '\n'; return 5;
  }
  goldengate::FAMEModelGraphResult graph;
  if (failed(goldengate::rewriteFAMEModelGraph(circuit, graph, error, false))) {
    llvm::errs() << error << '\n'; return 6;
  }
  if (failed(mlir::verify(*module))) return 7;
  if (failed(goldengate::emitSimulatorRTL(*module, argv[1], argv[3], error))) {
    llvm::errs() << error << '\n'; return 8;
  }
  llvm::outs() << "Original SPI controller normalized with production helper and rewritten: "
               << graph.definitions << " definitions, " << graph.clockDomains << " clock domains\n";
}
