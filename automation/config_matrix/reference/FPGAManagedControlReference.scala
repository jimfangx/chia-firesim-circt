import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.amba.axi4._
import freechips.rocketchip.diplomacy._
import midas.core._
import midas.widgets._
import midas.F1ShimHasPCIMPorts
import firesim.lib.nasti.NastiParameters

// Register-only widgets supply independently checked native bank word counts.
// Original Widget.memRegionSize and HasWidgets own all sizing, ordering,
// address-space checks and control interconnect construction. The stream
// engine is the real original Scala implementation, including its genHeader.
class AllocationReferenceBank(label: String, words: Int)(implicit p: Parameters) extends Widget {
  override def getWName = label
  lazy val module = new WidgetImp(this) {
    val io = IO(new WidgetIO)
    for (i <- 0 until words) attach(RegInit(0.U(32.W)), s"word$i")
    genCRFile()
    def genHeader(base: BigInt, regions: Map[String, BigInt], sb: StringBuilder): Unit = {}
  }
}

class FPGAManagedControlReference(registration: Seq[(String, Int)], sources: Seq[(String, Int)])
    (implicit p: Parameters) extends LazyModule with HasWidgets {
  val banks = registration.map { case (name, words) => addWidget(new AllocationReferenceBank(name, words)) }
  val engine = if (sources.isEmpty) None else Some(addWidget(new FPGAManagedStreamEngine(p,
    StreamEngineParameters(sources.zipWithIndex.map { case ((name, depth), i) =>
      StreamSourceParameters(name, i, depth, 64)
    }, Seq.empty))))
  val memory = engine.map { _ => AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves = Seq(AXI4SlaveParameters(address = Seq(AddressSet(0, (BigInt(1) << 22) - 1)),
      regionType = RegionType.UNCACHED, executable = false,
      supportsWrite = TransferSizes(64, 4096), supportsRead = TransferSizes(64, 4096),
      interleavedId = Some(0))), beatBytes = 64))) }
  for ((e, m) <- engine.zip(memory)) m := AXI4IdIndexer(4) := AXI4Buffer() := e.fpgaManagedAXI4NodeOpt.get
  lazy val module = new LazyModuleImp(this) {
    val ctrl = IO(Flipped(WidgetMMIO()))
    genCtrlIO(ctrl)
    val streams = IO(Flipped(Vec(sources.size, Decoupled(UInt(512.W)))))
    engine.foreach(e => e.streamsToHostCPU <> streams)
    val mem = memory.map { node =>
      val port = IO(new AXI4Bundle(node.in.head._1.params)); port <> node.in.head._1; port
    }
  }
}

object GenerateFPGAManagedControlReference extends App {
  require(args.length == 5, "directory, control-address-bits, control-id-bits, registration-tsv, sources-tsv")
  val directory = java.nio.file.Paths.get(args(0)); java.nio.file.Files.createDirectories(directory)
  def rows(path: String) = scala.io.Source.fromFile(path).getLines().filter(_.nonEmpty).map { line =>
    val fields = line.split("\\t"); require(fields.length == 2); fields(0) -> fields(1).toInt
  }.toSeq
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, args(1).toInt, args(2).toInt)
    case F1ShimHasPCIMPorts => false
  }
  val outer = LazyModule(new FPGAManagedControlReference(rows(args(3)), rows(args(4))))
  (new ChiselStage).emitVerilog(outer.module, Array("--target-dir", args(0)))
  outer.printMemoryMapSummary()
  val header = new StringBuilder
  outer.genWidgetHeaders(header, Map.empty[String, BigInt])
  java.nio.file.Files.write(directory.resolve("source-engine.const.h"), header.toString.getBytes(java.nio.charset.StandardCharsets.UTF_8))
  outer.engine.foreach(e => println("ENGINE_WORDS=" + e.module.numRegs))
}
