import chisel3._
import chisel3.experimental.DataMirror
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._
import midas.widgets._

// Probe the real programming schema. Counter observations are zero here;
// timing behavior is exercised separately by the composed native pipeline.
class BankedLLCProgrammingProbe(cfg: FirstReadyFCFSConfig) extends Module {
  val io = IO(new FirstReadyFCFSMMRegIO(cfg))
  def clear(data: Data): Unit = data match {
    case r: Record => r.elements.values.foreach(clear)
    case v: Vec[_] => v.foreach(clear)
    case b: Bits if DataMirror.directionOf(b) == ActualDirection.Output =>
      b := 0.U.asTypeOf(chiselTypeOf(b))
    case _ => ()
  }
  clear(io)
}

class BankedLLCFuncProbe extends Module {
  val io = IO(new FuncModelProgrammableRegs)
}

class BankedLLCProgrammingWidget(implicit p: Parameters) extends Widget {
  var catalogue: Seq[ujson.Obj] = Seq.empty
  lazy val module = new WidgetImp(this) {
    val io: WidgetIO = IO(new WidgetIO)
    val cfg = p(MemModelKey).asInstanceOf[FirstReadyFCFSConfig]
    require(cfg.useLLCModel && cfg.maxReads == 32 && cfg.maxWrites == 32)
    require(cfg.params.llcKey.get.banks == 2 && cfg.params.llcKey.get.sets.max == 2048)
    val schema = Module(new BankedLLCProgrammingProbe(cfg))
    val functional = Module(new BankedLLCFuncProbe)
    attachIO(schema.io)
    attachIO(functional.io)
    attach(0.U(2.W), "rrespError", ReadOnly, substruct = false)
    attach(0.U(2.W), "brespError", ReadOnly, substruct = false)
    genCRFile()

    def leaves(data: Data, name: String, parent: Data): Seq[(String, Bits, Data)] = data match {
      case r: Record => r.elements.toSeq.flatMap { case (n, d) =>
        leaves(d, if (name.isEmpty) n else name + "_" + n, r)
      }
      case v: Vec[_] => v.zipWithIndex.flatMap { case (d, i) => leaves(d, name + "_" + i, v) }
      case b: Bits => Seq((name, b, parent))
      case _ => Seq.empty
    }
    val fields = (leaves(schema.io, "", schema.io) ++
      leaves(functional.io, "", functional.io)).map { case (name, field, parent) =>
      val writable = DataMirror.directionOf(field) == ActualDirection.Input
      val default = parent match {
        case regs: HasProgrammableRegisters if regs.regMap.contains(field) => regs.regMap(field).default
        case _ => BigInt(0)
      }
      name -> ujson.Obj("width" -> field.getWidth, "writeable" -> writable, "initial" -> default.toLong)
    }.toMap
    val entries = crRegistry.getAllRegs.map { case (name, offset) =>
      val properties = fields.getOrElse(name,
        ujson.Obj("width" -> 2, "writeable" -> false, "initial" -> 0))
      ujson.Obj("name" -> name, "offset" -> offset, "properties" -> properties)
    }
    require(entries.size == 68)
    BankedLLCProgrammingWidget.this.catalogue = entries
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}

object GenerateBankedLLCProgrammingReference extends App {
  require(args.length == 2)
  implicit val p: Parameters = (if (args(1) == "34") new FRFCFS16GBQuadRankBankedLLC4MB() else new FRFCFS64GBQuadRankBankedLLC4MB()).toInstance.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
    case junctions.NastiKey => NastiParameters(64, 33, 4)
  }
  (new ChiselStage).emitVerilog({
    val widget = LazyModule(new BankedLLCProgrammingWidget)
    val module = widget.module
    java.nio.file.Files.write(java.nio.file.Paths.get(args(0), "catalogue.json"),
      ujson.write(ujson.Arr.from(widget.catalogue), indent = 2).getBytes(java.nio.charset.StandardCharsets.UTF_8))
    module
  }, Array("--target-dir", args(0)))
}
