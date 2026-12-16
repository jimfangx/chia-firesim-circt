#pragma once
#include "debug_rob_cycle_coordinator.h"
#include "VDebugROBSourceTop.h"
#include "debug_rob_access.h"
#include "verilated.h"
#include <memory>

// The generated top instantiates every original DPI module in reviewed source
// order. The original SV and C++ queue implementation are compiled unchanged.
// The access header only packs ports; it implements no trace/queue semantics.
class source_debug_rob : public debug_rob_backend {
  std::unique_ptr<VerilatedContext> context;
  std::unique_ptr<VDebugROBSourceTop> model;
  struct scoped_context {
    VerilatedContext *previous = Verilated::threadContextp();
    explicit scoped_context(VerilatedContext *active = nullptr) {
      if (active) Verilated::threadContextp(active);
    }
    ~scoped_context() { Verilated::threadContextp(previous); }
  };
  void inputs(const debug_rob_requests &requests) {
    if (requests.size() != debug_rob_endpoint_count)
      throw std::runtime_error("DebugROB source request count differs from model");
    for (unsigned i = 0; i < debug_rob_endpoint_count; ++i)
      debug_rob_set_request(*model, i, requests[i]);
  }
public:
  source_debug_rob(int argc, char **argv) {
    scoped_context restore;
    context = std::make_unique<VerilatedContext>();
    Verilated::threadContextp(context.get());
    context->threads(1);
    context->commandArgs(argc, argv);
    model = std::make_unique<VDebugROBSourceTop>(context.get());
    model->clocks = 0;
    for (unsigned i = 0; i < debug_rob_endpoint_count; ++i)
      debug_rob_set_request(*model, i, debug_rob_words(28, 0));
    model->eval();
  }
  debug_rob_requests prepare(const debug_rob_requests &requests) override {
    scoped_context restore(context.get());
    inputs(requests);
    model->clocks |= debug_rob_pop_mask;
    model->eval();
    context->timeInc(1);
    return debug_rob_responses(*model);
  }
  void complete(const debug_rob_requests &requests, const std::vector<bool> &events) override {
    scoped_context restore(context.get());
    inputs(requests);
    if (events.size() != debug_rob_endpoint_count)
      throw std::runtime_error("DebugROB source event count differs from model");
    uint32_t active = 0;
    for (unsigned i = 0; i < debug_rob_endpoint_count; ++i)
      if (events[i]) active |= uint32_t(1) << i;
    model->clocks |= active & ~debug_rob_pop_mask;
    model->eval();
    model->clocks &= debug_rob_pop_mask & ~active;
    model->eval();
    context->timeInc(1);
  }
  ~source_debug_rob() override {
    scoped_context restore(context.get());
    if (restore.previous == context.get()) restore.previous = Verilated::defaultContextp();
    model->final();
    model.reset();
    context.reset();
  }
};
