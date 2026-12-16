#pragma once
#include "VFlashHostTop.h"
#include "verilated.h"
#include <cstdint>
#include <memory>

struct flash_request {
  bool sck, cs, reset;
  uint8_t data, drive;
};
struct flash_response {
  uint8_t resolved, data, drive;
};
// Source-backed combinational pin exchange. There is no free-running clock:
// only changes to the supplied original SCK/CS/reset create source RTL events.
// Host stalls must not call this with another request until it is accepted.
class source_flash {
  std::unique_ptr<VerilatedContext> context;
  std::unique_ptr<VFlashHostTop> model;
  struct scoped_context {
    VerilatedContext *previous = Verilated::threadContextp();
    explicit scoped_context(VerilatedContext *active = nullptr) {
      if (active) Verilated::threadContextp(active);
    }
    ~scoped_context() { Verilated::threadContextp(previous); }
  };
public:
  source_flash(int argc,char **argv) {
    scoped_context restore;
    context=std::make_unique<VerilatedContext>();
    Verilated::threadContextp(context.get());
    context->threads(1);context->commandArgs(argc,argv);
    model=std::make_unique<VFlashHostTop>(context.get());
  }
  flash_response exchange(const flash_request &request) {
    scoped_context restore(context.get());model->sck=request.sck;model->cs=request.cs;model->reset=request.reset;
    model->mcu_out=request.data&15;model->mcu_drive=request.drive&15;
    model->eval();context->timeInc(1);
    return {uint8_t(model->resolved),uint8_t(model->flash_out),
            uint8_t(model->flash_drive)};
  }
  ~source_flash(){
    scoped_context restore(context.get());
    if (restore.previous == context.get())
      restore.previous = Verilated::defaultContextp();
    model->final();
    model.reset();
    context.reset();
  }
};
