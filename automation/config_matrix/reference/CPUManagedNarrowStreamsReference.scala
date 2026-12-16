import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.amba.axi4._
import freechips.rocketchip.diplomacy._
import midas.core._
import midas.widgets._
import firesim.lib.nasti.NastiParameters

// Elaborate the original complete engine, including its per-stream width
// adapters and source/sink FIFOs. No source control equations are copied here.
class CPUManagedNarrowStreamsReference(implicit p: Parameters) extends LazyModule {
  val parameters = StreamEngineParameters(
    Seq(StreamSourceParameters("source0", 0, 3, 64), StreamSourceParameters("source1", 1, 5, 64)),
    Seq(StreamSinkParameters("sink0", 0, 3, 64), StreamSinkParameters("sink1", 1, 5, 64)))
  val engine = LazyModule(new CPUManagedStreamEngine(p, parameters))
  val master = AXI4MasterNode(Seq(AXI4MasterPortParameters(Seq(
    AXI4MasterParameters(name = "reference", id = IdRange(0, 16))))))
  engine.cpuManagedAXI4NodeOpt.get := master

  lazy val module = new LazyModuleImp(this) {
    val axi = IO(Flipped(chiselTypeOf(master.out.head._1)))
    master.out.head._1 <> axi
    val ctrl = IO(new WidgetIO)
    engine.module.io <> ctrl
    val sources = IO(Flipped(Vec(2, Decoupled(UInt(512.W)))))
    val sinks = IO(Vec(2, Decoupled(UInt(512.W))))
    engine.streamsToHostCPU <> sources
    sinks <> engine.streamsFromHostCPU
  }
}

object GenerateCPUManagedNarrowStreamsReference extends App {
  require(args.length == 2)
  val width = args(1).toInt
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CPUManagedAXI4Key => Some(CPUManagedAXI4Params(64, width, 4))
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  (new ChiselStage).emitVerilog(LazyModule(new CPUManagedNarrowStreamsReference).module,
    Array("--target-dir", args(0)))
}
