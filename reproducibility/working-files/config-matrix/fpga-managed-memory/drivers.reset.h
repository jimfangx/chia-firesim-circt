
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
