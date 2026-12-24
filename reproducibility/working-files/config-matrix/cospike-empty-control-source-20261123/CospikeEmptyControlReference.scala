import chisel3.stage.ChiselStage
import chisel3.util.log2Up
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.LazyModule
import firesim.lib.nasti.NastiParameters
import midas.widgets.CtrlNastiKey
import firechip.bridgeinterfaces.{CospikeBridgeParams, SpikeCosimConfig, TraceBundleWidths}
import firechip.goldengateimplementations.CospikeBridgeModule
object CospikeEmptyControlReference extends App {
 for ((label, address, ids) <- Seq(("cpu",25,12),("vitis",12,1))) {
  implicit val p: Parameters = Parameters.empty.alterPartial {case CtrlNastiKey => NastiParameters(32,address,ids)}
  val widths=TraceBundleWidths(3,40,32,Some(64),64,40)
  val cfg=SpikeCosimConfig(isa="rv64gc",priv="MSU",pmpregions=8,maxpglevels=3,mem0_base=BigInt("80000000",16),mem0_size=BigInt(1)<<34,nharts=1,bootrom="0",has_dtm=false)
  val bridge=LazyModule(new CospikeBridgeModule(CospikeBridgeParams(widths,0,cfg)))
  val text=(new ChiselStage).emitChirrtl(bridge.module,Array("--target-dir",args(0)+"/stage-"+label))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)+"/source-"+label+".fir"),text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
  println(s"EMPTY_CONTROL $label ${bridge.module.numRegs} ${bridge.memRegionSize} $address $ids ${log2Up(0)}")
 }
}
