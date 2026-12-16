import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.LazyModule
import firesim.lib.nasti.NastiParameters
import midas.widgets.CtrlNastiKey
import firechip.bridgeinterfaces.{CospikeBridgeParams, SpikeCosimConfig, TraceBundleWidths}
import firechip.goldengateimplementations.CospikeBridgeModule

// Invoke the real source header generator after complete bridge elaboration.
object GenerateCospikeHeaderReference extends App {
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val variant = args(1).toInt
  val widths = if (variant == 0) TraceBundleWidths(3, 40, 32, Some(64), 64, 40)
    else if (variant == 1) TraceBundleWidths(5, 39, 31, None, 63, 39)
    else TraceBundleWidths(5, 8, 8, None, 8, 8)
  val cfg = SpikeCosimConfig(
    isa = if (variant == 1) "rv64gc_zicsr" else "rv64gc", priv = "MSU",
    pmpregions = if (variant == 1) 16 else if (variant == 2) 0 else 8,
    maxpglevels = if (variant == 1) 4 else if (variant == 2) 2 else 3,
    mem0_base = BigInt(if (variant == 2) "40000000" else "80000000", 16),
    mem0_size = BigInt(1) << (if (variant == 2) 32 else 34),
    nharts = if (variant == 1) 8 else if (variant == 2) 2 else 1,
    bootrom = if (variant == 1) "-1 0 1 23" else if (variant == 2) "1 2 3\n4 5 6" else "0", has_dtm = false,
    mem1_base = if (variant == 1) BigInt(1) << 34 else BigInt(0),
    mem1_size = if (variant == 1) BigInt(1) << 20 else BigInt(0),
    mem2_base = if (variant == 1) BigInt(1) << 35 else BigInt(0),
    mem2_size = if (variant == 1) BigInt(1) << 24 else BigInt(0))
  val hartid = if (variant == 1) 7 else if (variant == 2) 1 else 0
  val bridge = LazyModule(new CospikeBridgeModule(CospikeBridgeParams(widths, hartid, cfg)))
  val text = (new ChiselStage).emitChirrtl(bridge.module, Array("--target-dir", args(0) + "-stage"))
  val header = new StringBuilder
  bridge.module.genHeader(BigInt(0), Map.empty[String, BigInt], header)
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)), header.toString.getBytes(java.nio.charset.StandardCharsets.UTF_8))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0) + ".fir"), text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
