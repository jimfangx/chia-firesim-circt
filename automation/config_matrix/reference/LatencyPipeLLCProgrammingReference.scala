// See LICENSE for license details.
import chisel3._
import chisel3.experimental.DataMirror
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti.NastiParameters
import midas.models._
import midas.widgets._

// Original public programming schema and Widget register allocation. Zero
// counter observations here do not stand in for timing-model behavior.
class LatencyPipeLLCProgrammingProbe(cfg: LatencyPipeConfig)(implicit p: Parameters) extends Module {
  val io = IO(new LatencyPipeMMRegIO(cfg))
  def clear(data: Data): Unit = data match {
    case r: Record => r.elements.values.foreach(clear)
    case v: Vec[_] => v.foreach(clear)
    case b: Bits if DataMirror.directionOf(b) == ActualDirection.Output =>
      b := 0.U.asTypeOf(chiselTypeOf(b))
    case _ => ()
  }
  clear(io)
}
class LatencyPipeLLCFunctionalProbe extends Module {
  val io = IO(new FuncModelProgrammableRegs)
}
class LatencyPipeLLCProgrammingWidget(withLLC: Boolean)(implicit p: Parameters) extends Widget {
  var catalogue: Seq[ujson.Obj] = Seq.empty
  lazy val module = new WidgetImp(this) {
    val io: WidgetIO = IO(new WidgetIO)
    val cfg = p(MemModelKey).asInstanceOf[LatencyPipeConfig]
    require(cfg.useLLCModel == withLLC)
    val schema = Module(new LatencyPipeLLCProgrammingProbe(cfg))
    val functional = Module(new LatencyPipeLLCFunctionalProbe)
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
    LatencyPipeLLCProgrammingWidget.this.catalogue = crRegistry.getAllRegs.map { case (name, offset) =>
      ujson.Obj("name" -> name, "offset" -> offset, "properties" -> fields.getOrElse(name,
        ujson.Obj("width" -> 2, "writeable" -> false, "initial" -> 0)))
    }
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}
object GenerateLatencyPipeLLCProgrammingReference extends App {
  require(args.length == 4, "output addrBits maxFlight withLLC")
  val addrBits = args(1).toInt
  val flight = args(2).toInt
  val withLLC = args(3).toBoolean
  val config = if (withLLC) new LBP32R32WLLC4MB else new LBP32R32W
  implicit val p: Parameters = config.toInstance.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
    case junctions.NastiKey => NastiParameters(64, addrBits, 4)
    case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(1), Some(flight),
      Seq(AddressSet(BigInt(0), (BigInt(1) << addrBits) - 1))))
  }
  (new ChiselStage).emitVerilog({
    val widget = LazyModule(new LatencyPipeLLCProgrammingWidget(withLLC))
    val module = widget.module
    java.nio.file.Files.write(java.nio.file.Paths.get(args(0), "catalogue.json"),
      ujson.write(ujson.Arr.from(widget.catalogue), indent = 2).getBytes(java.nio.charset.StandardCharsets.UTF_8))
    module
  }, Array("--target-dir", args(0)))
}
