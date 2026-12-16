import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.{Config, Parameters}
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._
import midas.widgets._

// Parameter/clock wrapper only. Each child elaborates the complete original
// FIFO/first-ready timing model, optional LLC and response releaser. No native
// equations or state are imported into this reference.
class FASEDDDRReference(index: Int, kind: String, bits: Int) extends Module {
  require(index >= 0 && index < 8 && Set(33, 34, 36).contains(bits))
  val fcfs = kind == "fcfs" || kind == "fcfs-llc"
  val llc = kind.endsWith("-llc")
  require(Set("fcfs", "fcfs-llc", "frfcfs", "frfcfs-llc").contains(kind))
  val ids = if (llc) Seq(4, 7, 3, 8, 6, 5, 4, 3) else Seq(4, 7, 1, 2, 6, 5, 4, 16)
  val np = NastiParameters(Seq(64, 128, 32, 8, 256, 64, 16, 128)(index),
    Seq(35, 32, 40, 33, 36, 42, 35, 32)(index), ids(index))
  val flight = Seq(1, 10, 17, 33, 2, 8, 32, 4)(index)
  val base = if (fcfs) new FCFS16GBQuadRank else new FRFCFS16GBQuadRank
  val config = new Config(
    (if (llc) new WithLLCModel(2048, 8, banks = 2) else new Config(Parameters.empty)) ++
      new WithDramOrganization(4, 8, BigInt(1) << bits) ++ base)
  implicit val p: Parameters = config.toInstance.alterPartial {
    case junctions.NastiKey => np
    case CtrlNastiKey => NastiParameters(32, 25, 12)
    case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(if (flight == 10) 1 else 2),
      Some(flight), Seq(AddressSet(BigInt(0), (BigInt(1) << (np.addrBits - 1)) - 1))))
  }
  val cfg = p(MemModelKey)
  require(cfg.maxReads == math.min(if (fcfs) 16 else 32, flight))
  require(cfg.maxWrites == cfg.maxReads && cfg.useLLCModel == llc)
  val fire = IO(Input(Bool()))
  val modelReset = IO(Input(Bool()))
  val model = withClockAndReset((clock.asUInt & fire.asUInt).asBool.asClock, modelReset) {
    cfg.elaborate()
  }
  val io = IO(chiselTypeOf(model.io))
  io <> model.io
}

class MultiFASEDDDRReference(count: Int, kind: String, bits: Int) extends Module {
  require(count > 0 && count <= 8)
  for (i <- 0 until count) {
    val child = Module(new FASEDDDRReference(i, kind, bits))
    val fire = IO(Input(Bool())).suggestName(s"fire_$i"); child.fire := fire
    val modelReset = IO(Input(Bool())).suggestName(s"modelReset_$i"); child.modelReset := modelReset
    val model = IO(chiselTypeOf(child.io)).suggestName(s"model_$i"); model <> child.io
  }
}
object GenerateMultiFASEDDDRReference extends App {
  require(args.length == 4)
  (new ChiselStage).emitVerilog(new MultiFASEDDDRReference(args(1).toInt, args(2), args(3).toInt),
    Array("--target-dir", args(0)))
}
