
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
