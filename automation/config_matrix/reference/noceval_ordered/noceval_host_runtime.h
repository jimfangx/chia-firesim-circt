#pragma once
#include "source_noceval.h"
#include <memory>

// Original TrafficEval fatal is a workload result, independently of optional
// target assertion instrumentation. Retire it only after its target credit
// completes; computing a pre-edge response alone must not end a paused target.
class noceval_host_runtime {
  class watched_backend : public noceval_backend {
    std::unique_ptr<source_noceval> source;
    std::vector<noceval_endpoint> endpoints;
  public:
    bool pending_fatal = false;
    uint64_t pending_cycle = 0;
    std::string pending_endpoint;
    watched_backend(const std::vector<std::string> &args,
                    const std::vector<noceval_endpoint> &endpoints)
        : endpoints(endpoints) {
      std::vector<char *> argv;
      for (const auto &arg : args) argv.push_back(const_cast<char *>(arg.c_str()));
      source = std::make_unique<source_noceval>(int(argv.size()), argv.data());
    }
    noceval_requests evaluate(const noceval_requests &requests) override {
      auto responses = source->evaluate(requests);
      pending_fatal = false;
      for (unsigned i = 0; i < endpoints.size(); ++i)
        if (endpoints[i].kind == noceval_kind::egress && (responses.at(i).at(0) & 4)) {
          pending_fatal = true;
          pending_endpoint = endpoints[i].request;
          pending_cycle = 0;
          for (unsigned bit = 0; bit < 64; ++bit)
            pending_cycle |= uint64_t((requests.at(i).at((bit + 1) / 32) >>
                                      ((bit + 1) % 32)) & 1) << bit;
          break;
        }
      return responses;
    }
  };
  std::unique_ptr<watched_backend> source;
  std::unique_ptr<noceval_cycle_coordinator> coordinator;
  uint64_t retired = 0, failed_cycle = 0;
  bool failure = false;
  std::string failed_endpoint;

  void retire_completed_credit() {
    const auto completed = coordinator->completed_cycles();
    if (completed == retired) return;
    if (completed != retired + 1)
      throw std::runtime_error("NoCEval source retirement skipped a target credit");
    retired = completed;
    if (source->pending_fatal) {
      failure = true;
      failed_cycle = source->pending_cycle;
      failed_endpoint = source->pending_endpoint;
    }
  }
public:
  noceval_host_runtime(peek_poke_t &peek_poke,
                       const std::vector<std::string> &args,
                       const std::vector<noceval_endpoint> &endpoints) {
    if (endpoints.size() != noceval_endpoint_count)
      throw std::invalid_argument("NoCEval endpoint count differs from compiled original model");
    source = std::make_unique<watched_backend>(args, endpoints);
    coordinator = std::make_unique<noceval_cycle_coordinator>(peek_poke, *source, endpoints);
  }
  bool settle(const std::function<bool()> &service_bridges) {
    const bool ready = coordinator->settle(service_bridges);
    retire_completed_credit();
    return ready;
  }
  bool advance_one(const std::function<bool()> &service_bridges) {
    // Harvest any previously completed credit before another evaluation can
    // overwrite its source result. An unfinished aborted credit stays pending.
    if (!settle(service_bridges) || failure) return false;
    const bool completed = coordinator->advance_one(service_bridges);
    retire_completed_credit();
    return completed && !failure;
  }
  bool failed() const { return failure; }
  uint64_t failure_cycle() const { return failed_cycle; }
  const std::string &failure_endpoint() const { return failed_endpoint; }
  uint64_t completed_cycles() const { return coordinator->completed_cycles(); }
};
