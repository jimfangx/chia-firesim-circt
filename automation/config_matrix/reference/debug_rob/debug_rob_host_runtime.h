#pragma once
#include "source_debug_rob.h"
#include <memory>

class debug_rob_host_runtime {
  std::unique_ptr<source_debug_rob> source;
  std::unique_ptr<debug_rob_cycle_coordinator> coordinator;
public:
  debug_rob_host_runtime(peek_poke_t &peek_poke,
                         const std::vector<std::string> &args,
                         const std::vector<debug_rob_endpoint> &endpoints) {
    if (endpoints.size() != debug_rob_endpoint_count)
      throw std::invalid_argument("DebugROB endpoint count differs from compiled original model");
    unsigned pop_mask = 0;
    for (unsigned i = 0; i < endpoints.size(); ++i)
      if (endpoints[i].kind == debug_rob_kind::pop_trace) pop_mask |= 1u << i;
    if (pop_mask != debug_rob_pop_mask)
      throw std::invalid_argument("DebugROB pop layout differs from compiled original model");
    std::vector<char *> argv;
    for (auto &arg : args) argv.push_back(const_cast<char *>(arg.c_str()));
    source = std::make_unique<source_debug_rob>(int(argv.size()), argv.data());
    coordinator = std::make_unique<debug_rob_cycle_coordinator>(peek_poke, *source, endpoints);
  }
  bool settle(const std::function<bool()> &service_bridges) {
    return coordinator->settle(service_bridges);
  }
  bool advance_one(const std::function<bool()> &service_bridges) {
    return coordinator->advance_one(service_bridges);
  }
  uint64_t completed_cycles() const { return coordinator->completed_cycles(); }
};
