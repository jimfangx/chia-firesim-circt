import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._
import midas.widgets._

// Use the actual LBP configuration, edge-bound limits, runtime-setting defaults,
// Widget register generation and MCRFile transport. Only the four programming
// words are retained here; the read/write maxima occupy their production slots.
class LatencyPipeLimitsIO(writeBits: Int, readBits: Int)(implicit p: Parameters) extends WidgetIO {
  val writeLimit = Output(UInt(writeBits.W))
  val readLimit = Output(UInt(readBits.W))
}

class LatencyPipeLimitsWidget(implicit p: Parameters) extends Widget {
  lazy val module = new WidgetImp(this) {
    val cfg = p(MemModelKey)
    require(cfg.isInstanceOf[LatencyPipeConfig] && !cfg.useLLCModel)
    val io: LatencyPipeLimitsIO = IO(new LatencyPipeLimitsIO(
      chisel3.util.log2Ceil(cfg.maxWrites + 1), chisel3.util.log2Ceil(cfg.maxReads + 1)))
    val settings = Wire(new LatencyPipeMMRegIO(cfg))
    settings := DontCare
    for ((field, name) <- Seq(settings.writeLatency -> "writeLatency",
                             settings.readLatency -> "readLatency",
                             settings.writeMaxReqs -> "writeMaxReqs",
                             settings.readMaxReqs -> "readMaxReqs")) {
      genAndAttachReg(field, name, Some(settings.regMap(field).default.U))
    }
    io.writeLimit := settings.writeMaxReqs
    io.readLimit := settings.readMaxReqs
    genCRFile()
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}

object GenerateLatencyPipeLimitsReference extends App {
  require(args.length == 3)
  val capacity = args(1).toInt
  val flight = args(2).toInt
  val config = if (capacity == 32) new LBP32R32W else new WithDefaultMemModel
  implicit val p: Parameters = config.toInstance.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
    case junctions.NastiKey => NastiParameters(64, 33, 4)
    case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(1), Some(flight),
      Seq(AddressSet(BigInt(1) << 31, (BigInt(1) << 28) - 1))))
  }
  require(p(MemModelKey).maxReads == math.min(capacity, flight))
  require(p(MemModelKey).maxWrites == math.min(capacity, flight))
  (new ChiselStage).emitVerilog(LazyModule(new LatencyPipeLimitsWidget).module,
    Array("--target-dir", args(0)))
}
