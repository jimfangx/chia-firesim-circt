import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.amba.axi4._
import freechips.rocketchip.diplomacy._
import midas.core._
import midas.widgets._
import midas.F1ShimHasPCIMPorts
import firesim.lib.nasti.NastiParameters

// Original complete engine: per-stream circular buffers, credits, flush state,
// acknowledgement metadata queues, diplomatic arbitration, and real MMIO.
// No stream-control equations are copied into this wrapper.
class FPGAManagedStreamsReference(depths: Seq[Int])(implicit p: Parameters)
    extends LazyModule {
  val parameters = StreamEngineParameters(
    depths.zipWithIndex.map { case (depth, index) =>
      StreamSourceParameters(s"source$index", index, depth, 64)
    }, Seq.empty)
  val engine = LazyModule(new FPGAManagedStreamEngine(p, parameters))
  val memory = if (depths.nonEmpty) Some(AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves = Seq(AXI4SlaveParameters(
      address = Seq(AddressSet(0, (BigInt(1) << 64) - 1)),
      regionType = RegionType.UNCACHED, executable = false,
      supportsWrite = TransferSizes(64, 4096),
      supportsRead = TransferSizes(64, 4096),
      interleavedId = Some(0))), beatBytes = 64)))) else None
  memory.foreach { node =>
    node := AXI4IdIndexer(4) := AXI4Buffer() := engine.fpgaManagedAXI4NodeOpt.get
  }
  lazy val module = new LazyModuleImp(this) {
    val ctrl = IO(new WidgetIO)
    engine.module.io <> ctrl
    val sources = IO(Flipped(Vec(depths.size, Decoupled(UInt(512.W)))))
    engine.streamsToHostCPU <> sources
    val mem = memory.map { node =>
      val port = IO(new AXI4Bundle(node.in.head._1.params))
      port <> node.in.head._1
      port
    }
  }
}

object GenerateFPGAManagedStreamsReference extends App {
  require(args.length == 3, "directory, p2p=true|false, comma-separated depths")
  val p2p = args(1).toBoolean
  val depths = if (args(2).isEmpty) Seq.empty else args(2).split(',').map(_.toInt).toSeq
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case F1ShimHasPCIMPorts => p2p
    case CtrlNastiKey => if (p2p) NastiParameters(32, 25, 12) else NastiParameters(32, 12, 1)
  }
  val outer = LazyModule(new FPGAManagedStreamsReference(depths))
  (new ChiselStage).emitVerilog(outer.module, Array("--target-dir", args(0)))
  val header = new StringBuilder
  outer.engine.module.genHeader(BigInt(0x1000), Map.empty[String, BigInt], header)
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0), "source.const.h"),
    header.toString.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
