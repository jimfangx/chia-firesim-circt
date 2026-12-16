// Original-order NoCEval runtime with committed source-result propagation.
#ifndef FIRESIM_SOURCE_NOCEVAL
#error "NoCEval source runtime requires FIRESIM_SOURCE_NOCEVAL"
#endif
#include "bridges/clock.h"
#include "bridges/fased_memory_timing_model.h"
#include "bridges/groundtest.h"
#include "bridges/heartbeat.h"
#include "core/bridge_driver.h"
#include "core/simif.h"
#include "core/simulation.h"
#include "core/systematic_scheduler.h"
#include "noceval_endpoints.h"
#include "noceval_groundtest.h"
#include "noceval_host_runtime.h"

class firesim_top_t : public systematic_scheduler_t, public simulation_t {
  bool terminated = false;
  std::unique_ptr<noceval_host_runtime> source;
public:
  firesim_top_t(simif_t &simif, widget_registry_t &registry,
                const std::vector<std::string> &args)
      : systematic_scheduler_t(args), simulation_t(registry, args) {
    if (!registry.get_bridges<groundtest_t>().empty())
      throw std::invalid_argument("NoCEval GroundTest driver already registered");
    registry.add_widget(new groundtest_t(simif, args,
        GROUNDTESTBRIDGEMODULE_struct{noceval_groundtest_success_address}));
    source = std::make_unique<noceval_host_runtime>(
        registry.get_widget<peek_poke_t>(), args, noceval_host_endpoints());
    registry.add_widget(new heartbeat_t(simif, registry.get_widget<clockmodule_t>(), args));
    std::optional<uint64_t> profile_interval;
    for (const auto &arg : args)
      if (arg.find("+profile-interval=") == 0) {
        profile_interval = std::stoull(arg.substr(18));
        if (!*profile_interval) throw std::invalid_argument("Profile interval must exceed zero");
      }
    if (profile_interval)
      register_task(0, [this, profile_interval]() {
        for (auto *model : this->registry.get_bridges<FASEDMemoryTimingModel>()) model->profile();
        return *profile_interval;
      });
  }
  bool simulation_timed_out() override { return !terminated; }
  int simulation_run() override {
    int exit_code = 0;
    auto service_bridges = [&]() {
      for (auto *bridge : registry.get_all_bridges()) {
        bridge->tick();
        if (bridge->terminate()) {
          exit_code = bridge->exit_code();
          terminated = true;
          return false;
        }
      }
      return true;
    };
    auto source_failed = [&]() {
      if (!source->failed()) return false;
      exit_code = 1;
      terminated = true;
      return true;
    };
    while (!terminated && !finished_scheduled_tasks()) {
      if (!source->settle(service_bridges) || source_failed()) break;
      run_scheduled_tasks();
      const auto credit = get_largest_stepsize();
      for (uint32_t cycle = 0; cycle < credit && !terminated; ++cycle) {
        if (!service_bridges()) break;
        const bool advanced = source->advance_one(service_bridges);
        if (source_failed() || !advanced) break;
      }
    }
    // Observe an already completed final credit without flushing another edge
    // or evaluating a new callback. A pending aborted credit is not committed.
    if (terminated) source->settle([]() { return false; });
    else source->settle(service_bridges);
    if (source_failed())
      std::fprintf(stderr, "NoCEval source fatal after committed logical cycle %llu (%s)\n",
                   (unsigned long long)source->failure_cycle(),
                   source->failure_endpoint().c_str());
    return exit_code;
  }
};

std::unique_ptr<simulation_t>
create_simulation(simif_t &simif, widget_registry_t &registry,
                  const std::vector<std::string> &args) {
  return std::make_unique<firesim_top_t>(simif, registry, args);
}
