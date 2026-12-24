// Generated Print decoder boundary; platform allocation supplies MMIO and stream indices.
#pragma once
#include <memory>
#include <string>
#include <vector>
#include "bridges/synthesized_prints.h"
namespace goldengate_print {
inline std::unique_ptr<synthesized_prints_t> make_print_bridge_0(simif_t &sim, StreamEngine &stream, const PRINTBRIDGEMODULE_struct &mmio,
    unsigned widget_index, const std::vector<std::string> &args, unsigned stream_index) {
  return std::make_unique<synthesized_prints_t>(sim, stream, mmio, widget_index, args,
    std::vector<synthesized_prints_t::Print>{
      {1U, "[CIRCT_FEATURE] domain=0 cycles=%d wrap=%d\\n", std::vector<unsigned>{64U, 4U}},
    }, 16U, 65534U, stream_index, 6144U, ClockInfo{"uart_clock,clock_1000.0MHz,harnessbinder_clock,reference", 1U, 1U});
}
} // namespace goldengate_print
