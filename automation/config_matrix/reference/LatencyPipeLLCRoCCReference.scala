// See LICENSE for license details.
import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.AddressSet
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._

// Exact two retained RoccExampleConfig timing interfaces. Raw maxFlight128
// on main memory is capped by the original BaseParams(32,32); external MMIO
// retains maxFlight20 and32-beat transfers. Functional memory is separate.
class LatencyPipeLLCRoCCReference(addrBits: Int, flight: Int, beats: Int) extends Module {
  require((addrBits==32 && flight==128 && beats==8) ||
          (addrBits==31 && flight==20 && beats==32))
  val base=if(addrBits==32)BigInt("80000000",16) else BigInt("60000000",16)
  val mask=if(addrBits==32)BigInt("fffffff",16) else BigInt("1fffffff",16)
  implicit val p: Parameters = new LBP32R32WLLC4MB().toInstance.alterPartial {
    case junctions.NastiKey => NastiParameters(64,addrBits,4)
    case FasedAXI4Edge => Some(AXI4EdgeSummary(beats,beats,Some(8),Some(flight),Seq(AddressSet(base,mask))))
  }
  val cfg=p(MemModelKey)
  require(cfg.isInstanceOf[LatencyPipeConfig] && cfg.useLLCModel)
  require(cfg.maxReads==math.min(32,flight) && cfg.maxWrites==cfg.maxReads)
  val fire=IO(Input(Bool()))
  val modelReset=IO(Input(Bool()))
  val model=withClockAndReset((clock.asBool && fire).asClock,modelReset){cfg.elaborate()}
  val io=IO(chiselTypeOf(model.io));io<>model.io
}
object GenerateLatencyPipeLLCRoCCReference extends App {
  require(args.length==4,"output addrBits rawMaxFlight maxReadWriteBeats")
  (new ChiselStage).emitVerilog(new LatencyPipeLLCRoCCReference(args(1).toInt,args(2).toInt,args(3).toInt),
    Array("--target-dir",args(0)))
}
