#pragma once
#include "noceval_cycle_coordinator.h"
#include "VNoCEvalSourceTop.h"
#include "noceval_access.h"
#include "verilated.h"
#include <memory>

class source_noceval : public noceval_backend {
  std::unique_ptr<VerilatedContext> context;
  std::unique_ptr<VNoCEvalSourceTop> model;
  struct scoped_context {
    VerilatedContext *previous = Verilated::threadContextp();
    explicit scoped_context(VerilatedContext *active = nullptr) {
      if (active) Verilated::threadContextp(active);
    }
    ~scoped_context() { Verilated::threadContextp(previous); }
  };
public:
  source_noceval(int argc, char **argv) {
    scoped_context restore;
    context = std::make_unique<VerilatedContext>();
    Verilated::threadContextp(context.get());
    context->threads(1); context->commandArgs(argc, argv);
    model = std::make_unique<VNoCEvalSourceTop>(context.get());
    noceval_clock_low(*model);
    for (unsigned i = 0; i < noceval_endpoint_count; ++i)
      noceval_set_request(*model, i, noceval_words(7, 0));
    model->eval();
  }
  noceval_requests evaluate(const noceval_requests &requests) override {
    scoped_context restore(context.get());
    if (requests.size() != noceval_endpoint_count)
      throw std::runtime_error("NoCEval source endpoint count differs from compiled model");
    for (unsigned i = 0; i < noceval_endpoint_count; ++i)
      noceval_set_request(*model, i, requests[i]);
    noceval_clock_low(*model);
    model->eval();
    // Preserve the original simulator's order of noncommuting DPI callbacks.
    // This models one logical posedge: all requests are the same pre-edge
    // snapshot, each original BlackBox ticks once, and native registers capture
    // only the final complete response batch on the subsequent target STEP.
    for (unsigned i : noceval_callback_order) {
      noceval_clock_raise(*model, i);
      model->eval();
    }
    context->timeInc(1);
    return noceval_responses(*model);
  }
  ~source_noceval() override {
    scoped_context restore(context.get());
    if (restore.previous == context.get()) restore.previous = Verilated::defaultContextp();
    model->final(); model.reset(); context.reset();
  }
};
