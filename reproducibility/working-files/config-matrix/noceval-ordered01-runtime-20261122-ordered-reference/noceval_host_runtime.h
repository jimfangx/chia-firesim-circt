#pragma once
#include "source_noceval.h"
#include <memory>

class noceval_host_runtime {
  std::unique_ptr<source_noceval> source;
  std::unique_ptr<noceval_cycle_coordinator> coordinator;
public:
  noceval_host_runtime(peek_poke_t &peek_poke,
                       const std::vector<std::string> &args,
                       const std::vector<noceval_endpoint> &endpoints) {
    if (endpoints.size() != noceval_endpoint_count)
      throw std::invalid_argument("NoCEval endpoint count differs from compiled original model");
    std::vector<char *> argv;
    for (const auto &arg : args) argv.push_back(const_cast<char *>(arg.c_str()));
    source = std::make_unique<source_noceval>(int(argv.size()), argv.data());
    coordinator = std::make_unique<noceval_cycle_coordinator>(peek_poke, *source, endpoints);
  }
  bool settle(const std::function<bool()> &service_bridges) {
    return coordinator->settle(service_bridges);
  }
  bool advance_one(const std::function<bool()> &service_bridges) {
    return coordinator->advance_one(service_bridges);
  }
  uint64_t completed_cycles() const { return coordinator->completed_cycles(); }
};
