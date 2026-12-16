import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.lib.nasti.NastiParameters
import firechip.bridgeinterfaces.UARTKey
import firechip.goldengateimplementations.UARTBridgeModule
import midas.widgets._

// Instantiate complete original UART bridges, including their serial state,
// byte queues, programming registers and MCRFile. No bridge equations are copied.
class MultiUARTReference(count: Int)(implicit p: Parameters) extends LazyModule {
  val uarts = (0 until count).map(i => LazyModule(new UARTBridgeModule(UARTKey(i + 1))))
  lazy val module = new LazyModuleImp(this) {
    uarts.zipWithIndex.foreach { case (uart, i) =>
      val serial = IO(chiselTypeOf(uart.module.hPort)).suggestName(s"serial_$i")
      val control = IO(chiselTypeOf(uart.module.io)).suggestName(s"control_$i")
      uart.module.hPort <> serial
      uart.module.io <> control
    }
  }
}
object GenerateMultiUARTReference extends App {
  require(args.length == 2)
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 32, 12)
  }
  (new ChiselStage).emitVerilog(LazyModule(new MultiUARTReference(args(1).toInt)).module,
    Array("--target-dir", args(0)))
}
