import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import org.chipsalliance.diplomacy.lazymodule.{LazyModule, LazyModuleImp}
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import midas.widgets.AXI4AddressTranslation

// The independent per-bridge FPGATop host chain at the NASTI-to-AXI boundary.
// Shared region offsets use the same source allocation policy, with explicit
// small layouts covering shared holes, nonzero host bases and high guest bases.
class MultiFASEDHostReference(count: Int, physicalCuts: Boolean = false)(implicit p: Parameters) extends LazyModule {
  val idBits = Seq(4, 7, 1, 3)
  val addressBits = Seq(35, 32, 40, 40)
  def group(i: Int) = i % 4
  def sets(i: Int): Seq[AddressSet] = group(i) match {
    case 1 => Seq(AddressSet(0, 8191))
    case 3 => Seq(AddressSet(BigInt("400000000", 16), 4095))
    case _ => Seq(AddressSet(BigInt("80000000", 16), 4095)) ++
      (if (count >= 3) Seq(AddressSet(BigInt("80002000", 16), 4095)) else Seq())
  }
  def hostBase(i: Int): BigInt = group(i) match {
    case 1 => if (count == 2) 0 else 12288
    case 3 => 20480
    case _ => if (count == 2) 8192 else 0
  }
  val masters = Seq.tabulate(count) { i => AXI4MasterNode(Seq(AXI4MasterPortParameters(
    masters = Seq(AXI4MasterParameters(name = s"model_$i", id = IdRange(0, 1 << idBits(group(i))),
      aligned = true, maxFlight = Some(group(i) % 2 + 1)))))) }
  val memory = Seq.tabulate(count) { i => AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves = Seq(AXI4SlaveParameters(address = Seq(AddressSet(0, (BigInt(1) << 32) - 1)),
      regionType = RegionType.UNCACHED, executable = false,
      supportsRead = TransferSizes(1, 256), supportsWrite = TransferSizes(1, 256),
      interleavedId = Some(0))), beatBytes = 8))) }
  for (i <- 0 until count) {
    val addresses = sets(i)
    val offset = hostBase(i) - addresses.map(_.base).min
    memory(i) := AXI4Buffer() := AXI4AddressTranslation(offset, addresses, s"region_${group(i)}") :=
      AXI4Deinterleaver(if (physicalCuts) Seq(64,32,128,1)(group(i)) else if (group(i) == 3) 8 else 64) := masters(i)
  }
  lazy val module = new LazyModuleImp(this) {
    for (i <- 0 until count) {
      val target = IO(Flipped(new AXI4Bundle(AXI4BundleParameters(
        addrBits = addressBits(group(i)), dataBits = 64, idBits = idBits(group(i)))))).suggestName(s"target_$i")
      val host = IO(new AXI4Bundle(AXI4BundleParameters(
        addrBits = 32, dataBits = 64, idBits = idBits(group(i))))).suggestName(s"host_$i")
      masters(i).out.head._1 <> target
      host <> memory(i).in.head._1
    }
  }
}
object GenerateMultiFASEDHostReference extends App {
  implicit val p: Parameters = Parameters.empty
  val text = (new ChiselStage).emitChirrtl(LazyModule(new MultiFASEDHostReference(args(1).toInt, args.lift(2).contains("true"))).module,
    Array("--target-dir", args(0) + "-stage"))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)), text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
