// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem._

/** Repair the subsystem bus defaults inherited by nested WithCluster instances.
  * WithNBigCores already selects these location defaults for nested tiles.
  * Keep every cluster, tile, crossing policy and buffering parameter intact.
  */
class WithLibraryNestedClusterLocations extends Config((site, here, up) => {
  case ClustersLocated(location @ InCluster(parent)) =>
    up(ClustersLocated(location)).map {
      case attach: ClusterAttachParams => attach.crossingParams match {
        case crossing: RocketCrossingParams =>
          val master = crossing.master match {
            case port: HierarchicalElementMasterPortParams if port.where == SBUS =>
              port.copy(where = CSBUS(parent))
            case port => port
          }
          val slave = crossing.slave.copy(
            where = if (crossing.slave.where == CBUS) CCBUS(parent) else crossing.slave.where,
            blockerCtrlWhere = if (crossing.slave.blockerCtrlWhere == CBUS)
              CCBUS(parent) else crossing.slave.blockerCtrlWhere)
          attach.copy(crossingParams = crossing.copy(master = master, slave = slave,
            mmioBaseAddressPrefixWhere = if (crossing.mmioBaseAddressPrefixWhere == CBUS)
              CCBUS(parent) else crossing.mmioBaseAddressPrefixWhere))
        case other => throw new IllegalArgumentException(
          s"Nested cluster ${attach.clusterParams.clusterId} has unsupported crossing parameters: $other")
      }
      case other => throw new IllegalArgumentException(
        s"Nested cluster attachment requires a location adapter: $other")
    }
})

object LibraryClusterLocationParameters extends App {
  for (name <- scala.io.Source.fromFile(args(0)).getLines().filter(_.nonEmpty)) {
    val source = Class.forName(name).getConstructor().newInstance().asInstanceOf[Config]
    val repaired = new Config(new WithLibraryNestedClusterLocations ++ source)
    println(ujson.write(ujson.Obj("name" -> name,
      "original" -> LibraryConfigParameters.snapshot(source),
      "repaired" -> LibraryConfigParameters.snapshot(repaired),
      "originalTopology" -> LibraryTopologyParameters.snapshot(source),
      "repairedTopology" -> LibraryTopologyParameters.snapshot(repaired))))
  }
}
