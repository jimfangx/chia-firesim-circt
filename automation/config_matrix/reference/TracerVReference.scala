import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.LazyModule
import firesim.lib.nasti.NastiParameters
import midas.widgets.CtrlNastiKey
import firechip.bridgeinterfaces.TraceBundleWidths
import firechip.goldengateimplementations.TracerVBridgeModule

// Elaborate the real bridge, including triggers, MMIO and multi-arm scheduling.
object GenerateTracerVReference extends App {
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val widths = TraceBundleWidths(args(1).toInt, args(2).toInt, args(3).toInt,
    Option(args(6).toInt).filter(_ > 0), args(4).toInt, args(5).toInt)
  val text = (new ChiselStage).emitChirrtl(
    LazyModule(new TracerVBridgeModule(widths)).module,
    Array("--target-dir", args(0) + "-stage"))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)),
    text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
