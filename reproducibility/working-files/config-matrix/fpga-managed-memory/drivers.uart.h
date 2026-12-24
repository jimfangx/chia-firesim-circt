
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
