package configmatrix.remaining

import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem._
import freechips.rocketchip.tilelink.TLBusWrapperTopology
import freechips.rocketchip.devices.debug.{DebugModuleKey, DefaultDebugModuleParams}
import constellation.soc.{ConstellationSystemBusParams, ConstellationPeripheryBusParams}
import constellation.protocol.{GlobalTLNoCParams, SimpleTLNoCParams}
import radiance.subsystem._

class With4GiB extends WithExtMemSize(BigInt(4) << 30)
class With8GiB extends WithExtMemSize(BigInt(8) << 30)
class With2GiB extends WithExtMemSize(BigInt(2) << 30)
class WithTutorialCore extends freechips.rocketchip.rocket.WithNHugeCores(1)

// Keep the host TSI on port zero and terminate only the link(s) to absent chips.
class WithOneLinkOff extends chipyard.harness.WithSerialTLTiedOff(Some(Seq(1)))
class WithTwoLinksOff extends chipyard.harness.WithSerialTLTiedOff(Some(Seq(1,2)))

class WithFlatDebug extends Config(
  new chipyard.harness.WithTiedOffJTAG ++ new WithJtagDTM ++
  new Config((site,here,up) => { case DebugModuleKey => Some(DefaultDebugModuleParams(64)) }))

// Retain the topology and routing. The current harness exposes the reset
// setter on the control bus and uses underscores for SerialTL client names.
class WithBusNames extends Config((site,here,up) => {
  case TLNetworkTopologyLocated(InSubsystem) =>
    up(TLNetworkTopologyLocated(InSubsystem),site).map {
      case j: TLBusWrapperTopology =>
        new TLBusWrapperTopology(j.instantiations.map {
          case (CBUS,b: ConstellationPeripheryBusParams) =>
            val n = b.tlNoCParams.asInstanceOf[SimpleTLNoCParams]
            val m = n.nodeMappings
            CBUS -> b.copy(tlNoCParams=n.copy(nodeMappings=m.copy(
              outNodeMapping=m.outNodeMapping + ("reset_setter" -> 8))))
          case (SBUS,b: ConstellationSystemBusParams) if b.tlNoCParams.isInstanceOf[GlobalTLNoCParams] =>
            val n = b.tlNoCParams.asInstanceOf[GlobalTLNoCParams]
            val m = n.nodeMappings
            SBUS -> b.copy(tlNoCParams=n.copy(nodeMappings=m.copy(
              inNodeMapping=m.inNodeMapping + ("serial_tl" -> 2))))
          case x => x
        }, j.connections)
      case x => x
    }
})

// Keep the existing single core's parameters, including the original
// cache/coalescer selection. Supply the cluster that wires its barrier port.
class WithExistingCoreInCluster extends Config(
  new Config((site,here,up) => {
    case TilesLocated(InSubsystem) => Nil
    case TilesLocated(InCluster(0)) =>
      up(TilesLocated(InSubsystem)).map {
        case t: RadianceTileAttachParams =>
          t.copy(crossingParams=RocketCrossingParams(
            master=HierarchicalElementMasterPortParams.locationDefault(InCluster(0)),
            slave=HierarchicalElementSlavePortParams.locationDefault(InCluster(0)),
            mmioBaseAddressPrefixWhere=CCBUS(0)))
      }
  }) ++ new WithRadianceSharedMem(address=BigInt("ff000000",16),size=16<<10,numBanks=4,numWords=8) ++
  new WithRadianceCluster(0))

class WithBaseCluster extends Config(
  new WithRadianceCores(2,location=InCluster(0),useVxCache=false) ++
  new WithRadianceSharedMem(address=BigInt("ff000000",16),size=16<<10,numBanks=4,numWords=8) ++
  new WithCoalescer(nNewSrcIds=16) ++ new WithVortexL1Banks(nBanks=8) ++ new WithRadianceCluster(0))
