import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.LazyModule
import firesim.lib.nasti.NastiParameters
import midas.widgets.CtrlNastiKey
import firechip.bridgeinterfaces.TSIBridgeParams
import firechip.goldengateimplementations.TSIBridgeModule

// Exercise the real bridge's hardware and constructor for both memory modes.
object GenerateTSIMemoryReference extends App {
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val region = if (args(1) == "none") None else Some("MainMemory_0")
  val bridge = LazyModule(new TSIBridgeModule(TSIBridgeParams(region)))
  val fir = (new ChiselStage).emitChirrtl(bridge.module,
    Array("--target-dir", args(0) + "-stage"))
  val header = new StringBuilder
  bridge.module.genHeader(BigInt(256), Map("MainMemory_0" -> BigInt(-2147483648L)), header)
  def write(suffix: String, text: String): Unit =
    java.nio.file.Files.write(java.nio.file.Paths.get(args(0) + suffix),
      text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
  write(".fir", fir)
  write(".h", header.toString)
}
