// See LICENSE for license details.
package configmatrix
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.AddressSet
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import junctions.NastiKey
import midas.models._

object GenerateLatencyPipeLLCParameters extends App {
  implicit val p: Parameters = (new LBP32R32WLLC4MB).toInstance.alterPartial {
    case NastiKey => NastiParameters(64, 35, 4)
    case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(1), Some(10),
      Seq(AddressSet(BigInt(1) << 31, (BigInt(1) << 28) - 1))))
  }
  val cfg = p(MemModelKey)
  require(cfg.isInstanceOf[LatencyPipeConfig] && cfg.useLLCModel)
  val llc = cfg.params.llcKey.get
  require(cfg.params.maxReads == 32 && cfg.params.maxWrites == 32)
  require(llc.sets.max == 4096 && llc.ways.max == 8 && llc.mshrs.max == 8)
  println(ujson.write(ujson.Obj("profile" -> "LBP32R32WLLC4MB",
    "timing_model" -> cfg.getClass.getName, "use_llc" -> cfg.useLLCModel,
    "configured_reads" -> cfg.params.maxReads, "configured_writes" -> cfg.params.maxWrites,
    "edge_capped_reads" -> cfg.maxReads, "edge_capped_writes" -> cfg.maxWrites,
    "llc_max_sets" -> llc.sets.max, "llc_max_ways" -> llc.ways.max,
    "llc_max_mshrs" -> llc.mshrs.max), indent=2))
}
