package circtreference

import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem.{HierarchicalElementMasterPortParams,
  HierarchicalElementSlavePortParams, CCBUS, InCluster, RocketCrossingParams, WithCluster}
import freechips.rocketchip.rocket.WithNHugeCores

// Additional trace-wiring tests; these do not replace the named eight-tile
// ClusteredRocketConfig or alter any named target's clock or memory settings.
class MixedClusterTraceConfig extends Config(
  new WithNHugeCores(1) ++
  new WithNHugeCores(2, location = InCluster(0)) ++
  new WithCluster(0) ++
  new chipyard.config.AbstractConfig)

class NestedClusterTraceConfig extends Config(
  new WithNHugeCores(1, location = InCluster(1)) ++
  new WithNHugeCores(1, location = InCluster(0)) ++
  new WithCluster(1, location = InCluster(0), crossing = RocketCrossingParams(
    master = HierarchicalElementMasterPortParams.locationDefault(InCluster(0)),
    slave = HierarchicalElementSlavePortParams.locationDefault(InCluster(0)),
    mmioBaseAddressPrefixWhere = CCBUS(0))) ++
  new WithCluster(0) ++
  new chipyard.config.AbstractConfig)
