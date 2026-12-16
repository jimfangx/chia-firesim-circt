import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.lib.nasti.NastiParameters
import firechip.bridgeinterfaces.TSIBridgeParams
import firechip.goldengateimplementations.TSIBridgeModule
import midas.widgets._

// Complete original TSI bridges: countdown scheduling, both 16-word FIFOs,
// sampled and pulse registers, and the actual Widget/MCRFile AXI transport.
class MultiTSIReference(count: Int)(implicit p: Parameters) extends LazyModule {
  val bridges = Seq.fill(count)(LazyModule(new TSIBridgeModule(TSIBridgeParams(None))))
  lazy val module = new LazyModuleImp(this) {
    bridges.zipWithIndex.foreach { case (bridge, i) =>
      val serial = IO(chiselTypeOf(bridge.module.hPort)).suggestName(s"serial_$i")
      val control = IO(chiselTypeOf(bridge.module.io)).suggestName(s"control_$i")
      bridge.module.hPort <> serial
      bridge.module.io <> control
    }
  }
}
object GenerateMultiTSIReference extends App {
  require(args.length == 3)
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, args(2).toInt, 12)
  }
  (new ChiselStage).emitVerilog(LazyModule(new MultiTSIReference(args(1).toInt)).module,
    Array("--target-dir", args(0)))
}
