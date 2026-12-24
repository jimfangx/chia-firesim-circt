#include "core/config.h"
#include "core/simif.h"
#include <cstddef>
#define GET_INCLUDES
#include "FireSim-generated.const.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "FireSim-generated.const.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "FireSim-generated.const.h"

void constructors(simif_t &simif, widget_registry_t &registry, const std::vector<std::string> &args) {
#define GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "FireSim-generated.const.h"
}
