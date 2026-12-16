import chisel3._
import chisel3.experimental.DataMirror
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._
import midas.widgets._

// Elaborate the complete original timing model. The native comparison gates
// its clock to match the native targetFire enable; no model equations are
// reproduced in this reference.
class DRAMOrganizationReference(implicit p: Parameters) extends Module {
  val model = p(MemModelKey).elaborate()
  val io = IO(chiselTypeOf(model.io))
  io <> model.io
}

object DRAMOrganizationParameters {
  def apply(bits: Int, fcfs: Boolean, llc: Boolean): Parameters = {
    require(Set(33, 34, 36).contains(bits))
    val base = if (fcfs) new FCFS16GBQuadRank else new FRFCFS16GBQuadRank
    val config = new org.chipsalliance.cde.config.Config(
      (if (llc) new WithLLCModel(4096, 8) else new org.chipsalliance.cde.config.Config(Parameters.empty)) ++
        new WithDramOrganization(4, 8, BigInt(1) << bits) ++ base)
    config.toInstance.alterPartial {
      case junctions.NastiKey => NastiParameters(64, 37, 4)
      case CtrlNastiKey => NastiParameters(32, 25, 12)
      case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(1), Some(4),
        Seq(AddressSet(BigInt(1) << 36, (BigInt(1) << 28) - 1))))
    }
  }
}
object GenerateDRAMOrganizationReference extends App {
  require(args.length == 4)
  val llc = args(3).toBoolean
  implicit val p: Parameters = DRAMOrganizationParameters(args(1).toInt, args(2) == "fcfs", llc)
  val cfg = p(MemModelKey)
  require(cfg.maxReads == 4 && cfg.maxWrites == 4 && cfg.useLLCModel == llc)
  (new ChiselStage).emitVerilog(new DRAMOrganizationReference, Array("--target-dir", args(0)))
}

class DRAMOrganizationSchemaProbe(cfg: BaseConfig)(implicit p: Parameters) extends Module {
  val io = cfg match {
    case f: FIFOMASConfig => IO(new FIFOMASMMRegIO(f))
    case f: FirstReadyFCFSConfig => IO(new FirstReadyFCFSMMRegIO(f))
  }
  def clear(data: Data): Unit = data match {
    case r: Record => r.elements.values.foreach(clear)
    case v: Vec[_] => v.foreach(clear)
    case b: Bits if DataMirror.directionOf(b) == ActualDirection.Output => b := 0.U.asTypeOf(chiselTypeOf(b))
    case _ => ()
  }
  clear(io)
}
class DRAMOrganizationFunctionalProbe extends Module {
  val io = IO(new FuncModelProgrammableRegs)
}
class DRAMOrganizationProgrammingWidget(implicit p: Parameters) extends Widget {
  var catalogue: Seq[ujson.Obj] = Seq.empty
  lazy val module = new WidgetImp(this) {
    val io = IO(new WidgetIO)
    val schema = Module(new DRAMOrganizationSchemaProbe(p(MemModelKey)))
    val functional = Module(new DRAMOrganizationFunctionalProbe)
    attachIO(schema.io); attachIO(functional.io)
    attach(0.U(2.W), "rrespError", ReadOnly, substruct = false)
    attach(0.U(2.W), "brespError", ReadOnly, substruct = false)
    genCRFile()
    def leaves(data: Data, name: String, parent: Data): Seq[(String, Bits, Data)] = data match {
      case r: Record => r.elements.toSeq.flatMap { case (n, d) => leaves(d, if (name.isEmpty) n else name + "_" + n, r) }
      case v: Vec[_] => v.zipWithIndex.flatMap { case (d, i) => leaves(d, name + "_" + i, v) }
      case b: Bits => Seq((name, b, parent))
      case _ => Seq.empty
    }
    val fields = (leaves(schema.io, "", schema.io) ++ leaves(functional.io, "", functional.io)).map {
      case (name, field, parent) =>
        val default = parent match {
          case regs: HasProgrammableRegisters if regs.regMap.contains(field) => regs.regMap(field).default
          case _ => BigInt(0)
        }
        name -> ujson.Obj("width" -> field.getWidth,
          "writeable" -> (DataMirror.directionOf(field) == ActualDirection.Input), "initial" -> default.toLong)
    }.toMap
    DRAMOrganizationProgrammingWidget.this.catalogue = crRegistry.getAllRegs.map { case (name, offset) =>
      ujson.Obj("name" -> name, "offset" -> offset,
        "properties" -> fields.getOrElse(name, ujson.Obj("width" -> 2, "writeable" -> false, "initial" -> 0)))
    }
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}
object GenerateDRAMOrganizationProgrammingReference extends App {
  require(args.length == 4)
  implicit val p: Parameters = DRAMOrganizationParameters(args(1).toInt, args(2) == "fcfs", args(3).toBoolean)
  (new ChiselStage).emitVerilog({
    val widget = LazyModule(new DRAMOrganizationProgrammingWidget)
    val module = widget.module
    java.nio.file.Files.write(java.nio.file.Paths.get(args(0), "catalogue.json"),
      ujson.write(ujson.Arr.from(widget.catalogue), indent = 2).getBytes(java.nio.charset.StandardCharsets.UTF_8))
    module
  }, Array("--target-dir", args(0)))
}

object GenerateDRAMBankReference extends App {
  require(args.length == 2)
  val bits = args(1).toInt
  require(Set(33, 34, 36).contains(bits))
  val key = DramOrganizationParams(maxBanks = 8, maxRanks = 4, dramSize = BigInt(1) << bits)
  (new ChiselStage).emitVerilog(new BankStateTracker(key), Array("--target-dir", args(0)))
}

object CheckDRAMOrganizationConfigs extends App {
  val cases = Seq(
    ("FCFS8GBQuadRank", new FCFS8GBQuadRank, 33, true, false),
    ("FCFS8GBQuadRankLLC4MB", new FCFS8GBQuadRankLLC4MB, 33, true, true),
    ("FCFS16GBQuadRank", new FCFS16GBQuadRank, 34, true, false),
    ("FCFS16GBQuadRankLLC4MB", new FCFS16GBQuadRankLLC4MB, 34, true, true),
    ("FRFCFS8GBQuadRank", new FRFCFS8GBQuadRank, 33, false, false),
    ("FRFCFS8GBQuadRankLLC4MB", new FRFCFS8GBQuadRankLLC4MB, 33, false, true),
    ("FRFCFS16GBQuadRank", new FRFCFS16GBQuadRank, 34, false, false),
    ("FRFCFS16GBQuadRankLLC4MB", new FRFCFS16GBQuadRankLLC4MB, 34, false, true),
    ("FRFCFS64GBQuadRank", new FRFCFS64GBQuadRank, 36, false, false),
    ("FRFCFS64GBQuadRankLLC4MB", new FRFCFS64GBQuadRankLLC4MB, 36, false, true),
    ("DefaultF2FRFCFS16GBQuadRankConfig", new DefaultF2FRFCFS16GBQuadRankConfig, 34, false, false),
    ("DefaultF2FRFCFS64GBQuadRankConfig", new DefaultF2FRFCFS64GBQuadRankConfig, 36, false, false),
    ("DefaultF2LLCConfig", new DefaultF2LLCConfig, 36, false, true))
  val checked = cases.map { case (name, config, bits, fcfs, llc) =>
    implicit val p: Parameters = config.toInstance
    val cfg = p(MemModelKey).asInstanceOf[DRAMBaseConfig]
    require(cfg.dramKey.dramSize == (BigInt(1) << bits) && cfg.dramKey.rowBits == bits - 8)
    require(cfg.dramKey.maxRanks == 4 && cfg.dramKey.maxBanks == 8)
    require(cfg.isInstanceOf[FIFOMASConfig] == fcfs && cfg.useLLCModel == llc)
    require(cfg.maxReads == (if (fcfs) 16 else 32) && cfg.maxWrites == cfg.maxReads)
    if (name.startsWith("DefaultF2")) {
      require(p(midas.core.HostMemChannelKey).size == (BigInt(1) << 36))
      require(p(midas.F1ShimHasPCIMPorts))
    }
    ujson.Obj("name" -> name, "size_bits" -> bits, "row_bits" -> cfg.dramKey.rowBits,
      "ranks" -> cfg.dramKey.maxRanks, "banks" -> cfg.dramKey.maxBanks,
      "fcfs" -> fcfs, "llc" -> llc, "max_reads" -> cfg.maxReads, "max_writes" -> cfg.maxWrites)
  }
  println(ujson.write(ujson.Obj("passed" -> true, "configurations" -> ujson.Arr.from(checked))))
}
