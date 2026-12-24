
#ifdef GET_INCLUDES
#include "bridges/fpga_managed_stream.h"
#endif // GET_INCLUDES
#ifdef GET_MANAGED_STREAM_CONSTRUCTOR
registry.add_widget(new FPGAManagedStreamWidget(
  simif,
  0,
  args,
  std::vector<FPGAManagedStreams::StreamParameters>{
    FPGAManagedStreams::StreamParameters(std::string("TRACERVBRIDGEMODULE_0_to_cpu_stream"), 524288U, 448ULL, 452ULL, 456ULL, 460ULL, 464ULL, 468ULL, 472ULL),
    FPGAManagedStreams::StreamParameters(std::string("PRINTBRIDGEMODULE_0_to_cpu_stream"), 524288U, 476ULL, 480ULL, 484ULL, 488ULL, 492ULL, 496ULL, 500ULL)
  }
));
#endif // GET_MANAGED_STREAM_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/master.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(SIMULATIONMASTER_struct, INIT_DONE) == 0 * sizeof(uint64_t), "invalid INIT_DONE");
static_assert(offsetof(SIMULATIONMASTER_struct, PRESENCE_READ) == 1 * sizeof(uint64_t), "invalid PRESENCE_READ");
static_assert(offsetof(SIMULATIONMASTER_struct, PRESENCE_WRITE) == 2 * sizeof(uint64_t), "invalid PRESENCE_WRITE");
static_assert(sizeof(SIMULATIONMASTER_struct) == 3 * sizeof(uint64_t), "invalid structure");
#endif // SIMULATIONMASTER_checks
#ifdef GET_CORE_CONSTRUCTOR
registry.add_widget(new master_t(
  simif,
SIMULATIONMASTER_struct{
    .INIT_DONE = 640,
    .PRESENCE_READ = 644,
    .PRESENCE_WRITE = 648,
},
  0,
  args
));
#endif // GET_CORE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/clock.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, hCycle_0) == 0 * sizeof(uint64_t), "invalid hCycle_0");
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, hCycle_1) == 1 * sizeof(uint64_t), "invalid hCycle_1");
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, hCycle_latch) == 2 * sizeof(uint64_t), "invalid hCycle_latch");
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, tCycle_0) == 3 * sizeof(uint64_t), "invalid tCycle_0");
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, tCycle_1) == 4 * sizeof(uint64_t), "invalid tCycle_1");
static_assert(offsetof(CLOCKBRIDGEMODULE_struct, tCycle_latch) == 5 * sizeof(uint64_t), "invalid tCycle_latch");
static_assert(sizeof(CLOCKBRIDGEMODULE_struct) == 6 * sizeof(uint64_t), "invalid structure");
#endif // CLOCKBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new clockmodule_t(
  simif,
CLOCKBRIDGEMODULE_struct{
    .hCycle_0 = 576,
    .hCycle_1 = 580,
    .hCycle_latch = 584,
    .tCycle_0 = 588,
    .tCycle_1 = 592,
    .tCycle_latch = 596,
},
  0,
  args
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/reset_pulse.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(RESETPULSEBRIDGEMODULE_struct, pulseLength) == 0 * sizeof(uint64_t), "invalid pulseLength");
static_assert(offsetof(RESETPULSEBRIDGEMODULE_struct, doneInit) == 1 * sizeof(uint64_t), "invalid doneInit");
static_assert(sizeof(RESETPULSEBRIDGEMODULE_struct) == 2 * sizeof(uint64_t), "invalid structure");
#endif // RESETPULSEBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new reset_pulse_t(
  simif,
RESETPULSEBRIDGEMODULE_struct{
    .pulseLength = 656,
    .doneInit = 660,
},
  0,
  args,
  1023U,
  50U
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/uart.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(UARTBRIDGEMODULE_struct, out_bits) == 0 * sizeof(uint64_t), "invalid out_bits");
static_assert(offsetof(UARTBRIDGEMODULE_struct, out_valid) == 1 * sizeof(uint64_t), "invalid out_valid");
static_assert(offsetof(UARTBRIDGEMODULE_struct, out_ready) == 2 * sizeof(uint64_t), "invalid out_ready");
static_assert(offsetof(UARTBRIDGEMODULE_struct, in_bits) == 3 * sizeof(uint64_t), "invalid in_bits");
static_assert(offsetof(UARTBRIDGEMODULE_struct, in_valid) == 4 * sizeof(uint64_t), "invalid in_valid");
static_assert(offsetof(UARTBRIDGEMODULE_struct, in_ready) == 5 * sizeof(uint64_t), "invalid in_ready");
static_assert(sizeof(UARTBRIDGEMODULE_struct) == 6 * sizeof(uint64_t), "invalid structure");
#endif // UARTBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new uart_t(
  simif,
UARTBRIDGEMODULE_struct{
    .out_bits = 544,
    .out_valid = 548,
    .out_ready = 552,
    .in_bits = 556,
    .in_valid = 560,
    .in_ready = 564,
},
  0,
  args
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/peek_poke.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(PEEKPOKEBRIDGEMODULE_struct, STEP) == 0 * sizeof(uint64_t), "invalid STEP");
static_assert(offsetof(PEEKPOKEBRIDGEMODULE_struct, DONE) == 1 * sizeof(uint64_t), "invalid DONE");
static_assert(offsetof(PEEKPOKEBRIDGEMODULE_struct, PRECISE_PEEKABLE) == 2 * sizeof(uint64_t), "invalid PRECISE_PEEKABLE");
static_assert(sizeof(PEEKPOKEBRIDGEMODULE_struct) == 3 * sizeof(uint64_t), "invalid structure");
#endif // PEEKPOKEBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new peek_poke_t(
  simif,
PEEKPOKEBRIDGEMODULE_struct{
    .STEP = 524,
    .DONE = 528,
    .PRECISE_PEEKABLE = 536,
},
  0,
  args,
  peek_poke_t::PortMap{{"reset", peek_poke_t::Port{.address = 532, .chunks = 1}}},
  peek_poke_t::PortMap{}
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/blockdev.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, read_latency) == 0 * sizeof(uint64_t), "invalid read_latency");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, write_latency) == 1 * sizeof(uint64_t), "invalid write_latency");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_nsectors) == 2 * sizeof(uint64_t), "invalid bdev_nsectors");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_max_req_len) == 3 * sizeof(uint64_t), "invalid bdev_max_req_len");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_valid) == 4 * sizeof(uint64_t), "invalid bdev_req_valid");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_write) == 5 * sizeof(uint64_t), "invalid bdev_req_write");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_offset) == 6 * sizeof(uint64_t), "invalid bdev_req_offset");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_len) == 7 * sizeof(uint64_t), "invalid bdev_req_len");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_tag) == 8 * sizeof(uint64_t), "invalid bdev_req_tag");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_req_ready) == 9 * sizeof(uint64_t), "invalid bdev_req_ready");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_data_valid) == 10 * sizeof(uint64_t), "invalid bdev_data_valid");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_data_data_upper) == 11 * sizeof(uint64_t), "invalid bdev_data_data_upper");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_data_data_lower) == 12 * sizeof(uint64_t), "invalid bdev_data_data_lower");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_data_tag) == 13 * sizeof(uint64_t), "invalid bdev_data_tag");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_data_ready) == 14 * sizeof(uint64_t), "invalid bdev_data_ready");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_data_upper) == 15 * sizeof(uint64_t), "invalid bdev_rresp_data_upper");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_data_lower) == 16 * sizeof(uint64_t), "invalid bdev_rresp_data_lower");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_tag) == 17 * sizeof(uint64_t), "invalid bdev_rresp_tag");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_valid) == 18 * sizeof(uint64_t), "invalid bdev_rresp_valid");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_ready) == 19 * sizeof(uint64_t), "invalid bdev_rresp_ready");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_wack_tag) == 20 * sizeof(uint64_t), "invalid bdev_wack_tag");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_wack_valid) == 21 * sizeof(uint64_t), "invalid bdev_wack_valid");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_wack_ready) == 22 * sizeof(uint64_t), "invalid bdev_wack_ready");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_reqs_pending) == 23 * sizeof(uint64_t), "invalid bdev_reqs_pending");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_wack_stalled) == 24 * sizeof(uint64_t), "invalid bdev_wack_stalled");
static_assert(offsetof(BLOCKDEVBRIDGEMODULE_struct, bdev_rresp_stalled) == 25 * sizeof(uint64_t), "invalid bdev_rresp_stalled");
static_assert(sizeof(BLOCKDEVBRIDGEMODULE_struct) == 26 * sizeof(uint64_t), "invalid structure");
#endif // BLOCKDEVBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new blockdev_t(
  simif,
BLOCKDEVBRIDGEMODULE_struct{
    .read_latency = 0,
    .write_latency = 4,
    .bdev_nsectors = 8,
    .bdev_max_req_len = 12,
    .bdev_req_valid = 16,
    .bdev_req_write = 20,
    .bdev_req_offset = 24,
    .bdev_req_len = 28,
    .bdev_req_tag = 32,
    .bdev_req_ready = 36,
    .bdev_data_valid = 40,
    .bdev_data_data_upper = 44,
    .bdev_data_data_lower = 48,
    .bdev_data_tag = 52,
    .bdev_data_ready = 56,
    .bdev_rresp_data_upper = 60,
    .bdev_rresp_data_lower = 64,
    .bdev_rresp_tag = 68,
    .bdev_rresp_valid = 72,
    .bdev_rresp_ready = 76,
    .bdev_wack_tag = 80,
    .bdev_wack_valid = 84,
    .bdev_wack_ready = 88,
    .bdev_reqs_pending = 92,
    .bdev_wack_stalled = 96,
    .bdev_rresp_stalled = 100,
},
  0,
  args,
  1,
  24
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/loadmem.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(LOADMEMWIDGET_struct, W_ADDRESS_H) == 0 * sizeof(uint64_t), "invalid W_ADDRESS_H");
static_assert(offsetof(LOADMEMWIDGET_struct, W_ADDRESS_L) == 1 * sizeof(uint64_t), "invalid W_ADDRESS_L");
static_assert(offsetof(LOADMEMWIDGET_struct, W_LENGTH) == 2 * sizeof(uint64_t), "invalid W_LENGTH");
static_assert(offsetof(LOADMEMWIDGET_struct, ZERO_OUT_DRAM) == 3 * sizeof(uint64_t), "invalid ZERO_OUT_DRAM");
static_assert(offsetof(LOADMEMWIDGET_struct, W_DATA) == 4 * sizeof(uint64_t), "invalid W_DATA");
static_assert(offsetof(LOADMEMWIDGET_struct, ZERO_FINISHED) == 5 * sizeof(uint64_t), "invalid ZERO_FINISHED");
static_assert(offsetof(LOADMEMWIDGET_struct, R_ADDRESS_H) == 6 * sizeof(uint64_t), "invalid R_ADDRESS_H");
static_assert(offsetof(LOADMEMWIDGET_struct, R_ADDRESS_L) == 7 * sizeof(uint64_t), "invalid R_ADDRESS_L");
static_assert(offsetof(LOADMEMWIDGET_struct, R_DATA) == 8 * sizeof(uint64_t), "invalid R_DATA");
static_assert(sizeof(LOADMEMWIDGET_struct) == 9 * sizeof(uint64_t), "invalid structure");
#endif // LOADMEMWIDGET_checks
#ifdef GET_CORE_CONSTRUCTOR
registry.add_widget(new loadmem_t(
  simif,
LOADMEMWIDGET_struct{
    .W_ADDRESS_H = 384,
    .W_ADDRESS_L = 388,
    .W_LENGTH = 392,
    .ZERO_OUT_DRAM = 396,
    .W_DATA = 400,
    .ZERO_FINISHED = 404,
    .R_ADDRESS_H = 408,
    .R_ADDRESS_L = 412,
    .R_DATA = 416,
},
  0,
  args,
  conf_target.mem,
  2U
));
#endif // GET_CORE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/tsibridge.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(TSIBRIDGEMODULE_struct, in_bits) == 0 * sizeof(uint64_t), "invalid in_bits");
static_assert(offsetof(TSIBRIDGEMODULE_struct, in_valid) == 1 * sizeof(uint64_t), "invalid in_valid");
static_assert(offsetof(TSIBRIDGEMODULE_struct, in_ready) == 2 * sizeof(uint64_t), "invalid in_ready");
static_assert(offsetof(TSIBRIDGEMODULE_struct, out_bits) == 3 * sizeof(uint64_t), "invalid out_bits");
static_assert(offsetof(TSIBRIDGEMODULE_struct, out_valid) == 4 * sizeof(uint64_t), "invalid out_valid");
static_assert(offsetof(TSIBRIDGEMODULE_struct, out_ready) == 5 * sizeof(uint64_t), "invalid out_ready");
static_assert(offsetof(TSIBRIDGEMODULE_struct, step_size) == 6 * sizeof(uint64_t), "invalid step_size");
static_assert(offsetof(TSIBRIDGEMODULE_struct, done) == 7 * sizeof(uint64_t), "invalid done");
static_assert(offsetof(TSIBRIDGEMODULE_struct, start) == 8 * sizeof(uint64_t), "invalid start");
static_assert(sizeof(TSIBRIDGEMODULE_struct) == 9 * sizeof(uint64_t), "invalid structure");
#endif // TSIBRIDGEMODULE_checks
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new tsibridge_t(
  simif,
  registry.get_widget<loadmem_t>(),
TSIBRIDGEMODULE_struct{
    .in_bits = 320,
    .in_valid = 324,
    .in_ready = 328,
    .out_bits = 332,
    .out_valid = 336,
    .out_ready = 340,
    .step_size = 344,
    .done = 348,
    .start = 352,
},
  0,
  args,
  true,
  -2147483648ULL
));
#endif // GET_BRIDGE_CONSTRUCTOR

#ifdef GET_INCLUDES
#include "bridges/fased_memory_timing_model.h"
#endif // GET_INCLUDES
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new FASEDMemoryTimingModel(
  simif,
  AddressMap{
    std::vector<std::pair<std::string, uint32_t>>{
      { std::string("writeLatency"), 128U },
      { std::string("readLatency"), 132U },
      { std::string("writeMaxReqs"), 136U },
      { std::string("readMaxReqs"), 140U },
      { std::string("writeOutstandingHistogram_0"), 144U },
      { std::string("writeOutstandingHistogram_1"), 148U },
      { std::string("writeOutstandingHistogram_2"), 152U },
      { std::string("writeOutstandingHistogram_3"), 156U },
      { std::string("writeOutstandingHistogram_4"), 160U },
      { std::string("readOutstandingHistogram_0"), 164U },
      { std::string("readOutstandingHistogram_1"), 168U },
      { std::string("readOutstandingHistogram_2"), 172U },
      { std::string("readOutstandingHistogram_3"), 176U },
      { std::string("readOutstandingHistogram_4"), 180U },
      { std::string("totalWriteBeats"), 184U },
      { std::string("totalReadBeats"), 188U },
      { std::string("totalWrites"), 192U },
      { std::string("totalReads"), 196U },
      { std::string("relaxFunctionalModel"), 200U },
      { std::string("rrespError"), 204U },
      { std::string("brespError"), 208U },
    },
    std::vector<std::pair<std::string, uint32_t>>{
      { std::string("writeLatency"), 128U },
      { std::string("readLatency"), 132U },
      { std::string("writeMaxReqs"), 136U },
      { std::string("readMaxReqs"), 140U },
      { std::string("relaxFunctionalModel"), 200U },
    }
  },
  0,
  args,
  std::string("memory_stats0.csv"),
  1L << 35U
));
#endif // GET_BRIDGE_CONSTRUCTOR
// Allocated ordinary FPGA-managed Print bridges.
#ifdef GET_INCLUDES
#include <cstddef>
#include <cstdint>
#include "print-bridge-decoders.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(PRINTBRIDGEMODULE_struct, startCycleL) == 0 * sizeof(uint64_t), "invalid startCycleL");
static_assert(offsetof(PRINTBRIDGEMODULE_struct, startCycleH) == 1 * sizeof(uint64_t), "invalid startCycleH");
static_assert(offsetof(PRINTBRIDGEMODULE_struct, endCycleL) == 2 * sizeof(uint64_t), "invalid endCycleL");
static_assert(offsetof(PRINTBRIDGEMODULE_struct, endCycleH) == 3 * sizeof(uint64_t), "invalid endCycleH");
static_assert(offsetof(PRINTBRIDGEMODULE_struct, doneInit) == 4 * sizeof(uint64_t), "invalid doneInit");
static_assert(offsetof(PRINTBRIDGEMODULE_struct, flushNarrowPacket) == 5 * sizeof(uint64_t), "invalid flushNarrowPacket");
static_assert(sizeof(PRINTBRIDGEMODULE_struct) == 6 * sizeof(uint64_t), "invalid structure");
#endif // GET_SUBSTRUCT_CHECKS
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(goldengate_print::make_print_bridge_0(simif, *registry.get_stream_engine(), PRINTBRIDGEMODULE_struct{
  /* startCycleL */ 608ULL,
  /* startCycleH */ 612ULL,
  /* endCycleL */ 616ULL,
  /* endCycleH */ 620ULL,
  /* doneInit */ 624ULL,
  /* flushNarrowPacket */ 628ULL,
}, 0U, args, 1U).release());
#endif // GET_BRIDGE_CONSTRUCTOR
// Allocated ordinary FPGA-managed TracerV bridges.
#ifdef GET_INCLUDES
#include <cstddef>
#include <cstdint>
#include "bridges/tracerv.h"
#endif // GET_INCLUDES
#ifdef GET_SUBSTRUCT_CHECKS
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, initDone) == 0 * sizeof(uint64_t), "invalid initDone");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, traceEnable) == 1 * sizeof(uint64_t), "invalid traceEnable");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerPCStartHigh) == 2 * sizeof(uint64_t), "invalid hostTriggerPCStartHigh");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerPCStartLow) == 3 * sizeof(uint64_t), "invalid hostTriggerPCStartLow");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerPCEndHigh) == 4 * sizeof(uint64_t), "invalid hostTriggerPCEndHigh");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerPCEndLow) == 5 * sizeof(uint64_t), "invalid hostTriggerPCEndLow");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerCycleCountStartHigh) == 6 * sizeof(uint64_t), "invalid hostTriggerCycleCountStartHigh");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerCycleCountStartLow) == 7 * sizeof(uint64_t), "invalid hostTriggerCycleCountStartLow");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerCycleCountEndHigh) == 8 * sizeof(uint64_t), "invalid hostTriggerCycleCountEndHigh");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerCycleCountEndLow) == 9 * sizeof(uint64_t), "invalid hostTriggerCycleCountEndLow");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerStartInst) == 10 * sizeof(uint64_t), "invalid hostTriggerStartInst");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerStartInstMask) == 11 * sizeof(uint64_t), "invalid hostTriggerStartInstMask");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerEndInst) == 12 * sizeof(uint64_t), "invalid hostTriggerEndInst");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, hostTriggerEndInstMask) == 13 * sizeof(uint64_t), "invalid hostTriggerEndInstMask");
static_assert(offsetof(TRACERVBRIDGEMODULE_struct, triggerSelector) == 14 * sizeof(uint64_t), "invalid triggerSelector");
static_assert(sizeof(TRACERVBRIDGEMODULE_struct) == 15 * sizeof(uint64_t), "invalid structure");
#endif // GET_SUBSTRUCT_CHECKS
#ifdef GET_BRIDGE_CONSTRUCTOR
registry.add_widget(new tracerv_t(simif, *registry.get_stream_engine(), TRACERVBRIDGEMODULE_struct{
  /* initDone */ 256ULL,
  /* traceEnable */ 260ULL,
  /* hostTriggerPCStartHigh */ 264ULL,
  /* hostTriggerPCStartLow */ 268ULL,
  /* hostTriggerPCEndHigh */ 272ULL,
  /* hostTriggerPCEndLow */ 276ULL,
  /* hostTriggerCycleCountStartHigh */ 280ULL,
  /* hostTriggerCycleCountStartLow */ 284ULL,
  /* hostTriggerCycleCountEndHigh */ 288ULL,
  /* hostTriggerCycleCountEndLow */ 292ULL,
  /* hostTriggerStartInst */ 296ULL,
  /* hostTriggerStartInstMask */ 300ULL,
  /* hostTriggerEndInst */ 304ULL,
  /* hostTriggerEndInstMask */ 308ULL,
  /* triggerSelector */ 312ULL,
}, 0, args, 0, 6144, 1U, ClockInfo{"uart_clock,clock_1000.0MHz,harnessbinder_clock,reference", 1U, 1U}));
#endif // GET_BRIDGE_CONSTRUCTOR
