#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "FireSim-generated.const.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "FireSim-generated.const.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "FireSim-generated.const.h"
static_assert(conf_target.ctrl.id_bits==1 && conf_target.ctrl.addr_bits==12 && conf_target.ctrl.data_bits==32);
static_assert(conf_target.mem_num_channels==1 && conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(!conf_target.cpu_managed.has_value());
static_assert(conf_target.fpga_managed.has_value());
static_assert(conf_target.fpga_managed->id_bits==4 && conf_target.fpga_managed->addr_bits==22 && conf_target.fpga_managed->data_bits==512);

void instantiate(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args) {
#define GET_CORE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
