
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
