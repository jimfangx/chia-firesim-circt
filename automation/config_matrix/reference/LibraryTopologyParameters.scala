// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.{Config, Parameters}
import freechips.rocketchip.subsystem._
import freechips.rocketchip.devices.tilelink.{CLINTKey, PLICKey}

/** Independent checks of cache/topology/address-map keys beyond tile geometry. */
object LibraryTopologyParameters extends App {
  def encode(value: Any): ujson.Value = LibraryConfigParameters.encode(value)
  def snapshot(p: Parameters): ujson.Value = ujson.Obj(
    "blockBytes" -> p(CacheBlockBytes),
    "coherence" -> encode(p(SubsystemBankedCoherenceKey)),
    "broadcast" -> encode(p(BroadcastKey)),
    "topologies" -> ujson.Arr.from(p(PossibleTileLocations).distinct.map(loc =>
      ujson.Obj("location" -> encode(loc), "topology" -> encode(p(TLNetworkTopologyLocated(loc)))))),
    "clusterCoherence" -> ujson.Arr.from(p(PossibleTileLocations).collect {
      case InCluster(id) => ujson.Obj("clusterId" -> id,
        "coherence" -> encode(p(ClusterBankedCoherenceKey(id))))
    }),
    "clint" -> encode(p(CLINTKey)), "plic" -> encode(p(PLICKey)),
    "externalInterrupts" -> p(NExtTopInterrupts),
    "sbusMbusCrossing" -> encode(p(SbusToMbusXTypeKey)),
    "sbusCbusCrossing" -> encode(p(SbusToCbusXTypeKey)),
    "cbusPbusCrossing" -> encode(p(CbusToPbusXTypeKey)),
    "fbusSbusCrossing" -> encode(p(FbusToSbusXTypeKey)))

  for (name <- scala.io.Source.fromFile(args(0)).getLines().filter(_.nonEmpty)) {
    val source = Class.forName(name).getConstructor().newInstance().asInstanceOf[Config]
    val adapted = new Config(new WithLibraryFireSimClocking ++ source)
    val original = snapshot(source)
    require(original == snapshot(adapted), s"Adapter changed cache/topology Parameters: $name")
    println(ujson.write(ujson.Obj("name" -> name, "status" -> "verified", "architecture" -> original)))
  }
}
