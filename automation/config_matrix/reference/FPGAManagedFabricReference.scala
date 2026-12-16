import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.amba.axi4._
import freechips.rocketchip.diplomacy._

// Original diplomatic fabric only; no arbitration or buffering equations are
// reproduced here. The node chain matches FPGAManagedStreamEngine + FPGATop.
class FPGAManagedFabricReference(count: Int, addressBits: Int, physicalIDBits: Int)
    (implicit p: Parameters) extends LazyModule {
  val masters = AXI4MasterNode(Seq.tabulate(count) { i =>
    AXI4MasterPortParameters(Seq(AXI4MasterParameters(
      name = s"source$i", maxFlight = Some(16))))
  })
  val xbar = AXI4Xbar()
  xbar :=* AXI4Buffer() :=* masters
  val memory = AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves = Seq(AXI4SlaveParameters(
      address = Seq(AddressSet(0, (BigInt(1) << addressBits) - 1)),
      regionType = RegionType.UNCACHED, executable = false,
      supportsWrite = TransferSizes(64, 4096),
      supportsRead = TransferSizes(64, 4096), interleavedId = Some(0))),
    beatBytes = 64)))
  memory := AXI4IdIndexer(physicalIDBits) := AXI4Buffer() := xbar
  lazy val module = new LazyModuleImp(this) {
    val sources = IO(Flipped(Vec(count, new AXI4Bundle(masters.out.head._1.params))))
    (masters.out.map(_._1) zip sources).foreach { case (node, io) => node <> io }
    val mem = IO(new AXI4Bundle(memory.in.head._1.params))
    mem <> memory.in.head._1
  }
}
object GenerateFPGAManagedFabricReference extends App {
  require(args.length == 4, "directory source-count address-bits physical-id-bits")
  implicit val p: Parameters = Parameters.empty
  val outer = LazyModule(new FPGAManagedFabricReference(args(1).toInt, args(2).toInt, args(3).toInt))
  (new ChiselStage).emitVerilog(outer.module, Array("--target-dir", args(0)))
}
