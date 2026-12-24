#include <cstddef>
#include <cstdint>
#include <string_view>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
static_assert(conf_target.ctrl.id_bits==1 && conf_target.ctrl.addr_bits==12 && conf_target.ctrl.data_bits==32);
static_assert(conf_target.mem_num_channels==4 && conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(!conf_target.cpu_managed.has_value() && !conf_target.fpga_managed.has_value());
static_assert(conf_target.qsfp.data_bits==256 && conf_target.qsfp.num_channels==0);
static_assert(std::string_view(conf_target.target_name)=="~Literal|Original>name");
void instantiate(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args) {
#define GET_CORE_CONSTRUCTOR
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#undef GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "csv-engine-free-publication.json-mem4-seed1.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
