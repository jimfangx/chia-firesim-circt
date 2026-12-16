package midas.core

import chisel3._
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import firesim.lib.bridgeutils._
import firesim.lib.nasti.NastiParameters
import firrtl.annotations.ReferenceTarget
import midas.widgets._
import org.json4s._
import org.json4s.native.JsonMethods._

// Probe the actual FPGATop constructor and diplomatic-node selection. The
// bridge bodies are never elaborated; this is not a complete RTL/platform test.
class StreamSelectionProbeIO extends Bundle { val clock = Input(Clock()); val reset = Input(Bool()) }
abstract class StreamSelectionProbe(implicit p: Parameters)
    extends BridgeModule[HostPortIO[StreamSelectionProbeIO]] {
  lazy val module = new BridgeModuleImp(this) {
    val io = IO(new WidgetIO)
    val hPort = IO(HostPort(new StreamSelectionProbeIO))
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}
class HostStreamSelectionProbe(implicit p: Parameters) extends StreamSelectionProbe with StreamToHostCPU {
  def toHostCPUQueueDepth = 8192
}
class PeerStreamSelectionProbe(implicit p: Parameters) extends StreamSelectionProbe with StreamToPeerFPGA {
  def peerFPGAMaxAddrRangeInBeats = 8192
}
object GenerateFPGATopStreamSelectionReference extends App {
  require(args.length == 1, "output JSON")
  val cases = Seq(
    ("empty", "cpu", false, false, true),
    ("ordinary-cpu", "cpu", true, false, true),
    ("ordinary-fpga-no-cpu-key", "fpga", true, false, false),
    ("ordinary-fpga-retained-cpu-key", "fpga", true, false, true),
    ("peer-only", "cpu", false, true, true),
    ("cpu-and-peer", "cpu", true, true, true),
    ("fpga-and-peer", "fpga", true, true, true))
  val rows = cases.map { case (label, engine, host, peer, cpuKey) =>
    val classes = (if(host) Seq("HostStreamSelectionProbe") else Seq()) ++
      (if(peer) Seq("PeerStreamSelectionProbe") else Seq())
    val annotations = classes.zipWithIndex.map { case (cls, i) =>
      BridgeIOAnnotation(ReferenceTarget("StreamSelection", "StreamSelection", Nil, s"probe$i", Nil),
        Map.empty[String,String], None, "midas.core." + cls, None)
    }
    implicit val p: Parameters = Parameters.empty.alterPartial {
      case SimWrapperKey => SimWrapperConfig(annotations, Map())
      case HostMemNumChannels => 1
      case HostMemChannelKey => HostMemChannelParams(BigInt(1)<<34,8,16)
      case CtrlNastiKey => NastiParameters(32,25,12)
      case CPUManagedAXI4Key => if(cpuKey) Some(CPUManagedAXI4Params(64,512,16)) else None
      case FPGAManagedAXI4Key => Some(FPGAManagedAXI4Params(BigInt(1)<<22,512,4,
        TransferSizes(64,4096),TransferSizes(64,4096)))
      case StreamEngineInstantiatorKey => (e: StreamEngineParameters, p: Parameters) =>
        if(engine == "fpga") new FPGAManagedStreamEngine(p,e) else new CPUManagedStreamEngine(p,e)
      case FPGAStreamEngineInstantiatorKey => (e: StreamEngineParameters, p: Parameters) => new FPGAManagedStreamEngine(p,e)
      case ToCPUStreamAllocatorKey => new StreamAllocator
      case FromCPUStreamAllocatorKey => new StreamAllocator
      case ToPeerFPGAStreamAllocatorKey => new StreamAllocator
    }
    val top=LazyModule(new FPGATop)
    val physical=top.fpgaManagedAXI4NodeTuple.map { case (_,params) =>
      JObject("addr_bits"->JInt(params.axi4BundleParams.addrBits),"data_bits"->JInt(params.dataBits),"id_bits"->JInt(params.idBits))
    }.getOrElse(JNull)
    JObject("case"->JString(label),"ordinary_engine_present"->JBool(top.streamingEngine.nonEmpty),
      "peer_engine_present"->JBool(top.fpgaStreamingEngine.nonEmpty),
      "cpu_node_present"->JBool(top.cpuManagedAXI4NodeTuple.nonEmpty),"fpga_node"->physical)
  }
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)),pretty(render(JArray(rows.toList))).getBytes("UTF-8"))
}
