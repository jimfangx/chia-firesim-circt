import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import midas.widgets._
import firesim.lib.nasti.NastiParameters

// Elaborates the source widget, including its real MMIO transport and queue.
class LoadMemAddressReference(bits: Int)(implicit p: Parameters) extends LazyModule {
  val widget = LazyModule(new LoadMemWidget(BigInt(1) << bits))
  val memory = AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves = Seq(AXI4SlaveParameters(
      address = Seq(AddressSet(0, (BigInt(1) << bits) - 1)),
      regionType = RegionType.UNCACHED, executable = false,
      supportsWrite = TransferSizes(1, 256), supportsRead = TransferSizes(1, 256),
      interleavedId = Some(0))), beatBytes = 8)))
  memory := widget.toHostMemory
  lazy val module = new LazyModuleImp(this) {
    val ctrl = IO(chiselTypeOf(widget.module.io.ctrl))
    val mem = IO(new AXI4Bundle(memory.in.head._1.params))
    ctrl <> widget.module.io.ctrl
    mem <> memory.in.head._1
  }
}

object GenerateLoadMemAddressReference extends App {
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val text = (new ChiselStage).emitChirrtl(
    LazyModule(new LoadMemAddressReference(args(1).toInt)).module,
    Array("--target-dir", args(0) + "-stage"))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)),
    text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
