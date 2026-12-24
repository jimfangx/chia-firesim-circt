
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
