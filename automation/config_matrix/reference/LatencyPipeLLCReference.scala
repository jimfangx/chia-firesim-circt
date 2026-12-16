// See LICENSE for license details.
import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.AddressSet
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._

// Clock/parameter adapter only: the original LatencyPipe owns its LLC,
// SplitTransactionModel counters, latency queues and AXI4Releaser.
class LatencyPipeLLCReference(addrBits: Int, flight: Int, withLLC: Boolean) extends Module {
  require(Set(32, 35).contains(addrBits) && Set(10, 32).contains(flight))
  val np = NastiParameters(64, addrBits, 4)
  val config = if (withLLC) new LBP32R32WLLC4MB else new LBP32R32W
  implicit val p: Parameters = config.toInstance.alterPartial {
    case junctions.NastiKey => np
    case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(1), Some(flight),
      Seq(AddressSet(BigInt(0), (BigInt(1) << addrBits) - 1))))
  }
  val cfg = p(MemModelKey)
  require(cfg.isInstanceOf[LatencyPipeConfig] && cfg.useLLCModel == withLLC)
  require(cfg.maxReads == flight && cfg.maxWrites == flight)
  val fire = IO(Input(Bool()))
  val modelReset = IO(Input(Bool()))
  val model = withClockAndReset((clock.asBool && fire).asClock, modelReset) {
    cfg.elaborate()
  }
  val io = IO(chiselTypeOf(model.io))
  io <> model.io
}

object GenerateLatencyPipeLLCReference extends App {
  require(args.length == 4, "output addrBits maxFlight withLLC")
  (new ChiselStage).emitVerilog(new LatencyPipeLLCReference(
    args(1).toInt, args(2).toInt, args(3).toBoolean), Array("--target-dir", args(0)))
}
