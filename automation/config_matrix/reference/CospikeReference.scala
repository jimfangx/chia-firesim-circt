import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.LazyModule
import firesim.lib.nasti.NastiParameters
import midas.widgets.CtrlNastiKey
import firechip.bridgeinterfaces.{CospikeBridgeParams, SpikeCosimConfig, TraceBundleWidths}
import firechip.goldengateimplementations.CospikeBridgeModule

// Elaborate the actual source bridge, including its empty CRFile and stream
// interface. Keep packet construction and sequencing in the source implementation.
object GenerateCospikeReference extends App {
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val widths = TraceBundleWidths(args(1).toInt, args(2).toInt, args(3).toInt,
    Option(args(6).toInt).filter(_ >= 0), args(4).toInt, args(5).toInt)
  val cfg = SpikeCosimConfig(isa = "rv64gc", priv = "MSU", pmpregions = 8,
    maxpglevels = 3, mem0_base = BigInt("80000000", 16),
    mem0_size = BigInt(1) << 34, nharts = 1, bootrom = "0", has_dtm = false)
  val text = (new ChiselStage).emitChirrtl(
    LazyModule(new CospikeBridgeModule(CospikeBridgeParams(widths, 0, cfg))).module,
    Array("--target-dir", args(0) + "-stage"))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)),
    text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
