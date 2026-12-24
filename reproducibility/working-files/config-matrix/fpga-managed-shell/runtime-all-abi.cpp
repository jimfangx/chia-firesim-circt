#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "drivers.all.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "drivers.all.h"
#undef GET_SUBSTRUCT_CHECKS
void construct(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args,const TargetConfig &conf_target) {
#define GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "drivers.all.h"
}
