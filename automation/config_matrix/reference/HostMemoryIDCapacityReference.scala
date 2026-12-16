import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import org.chipsalliance.diplomacy.lazymodule.{LazyModule, LazyModuleImp}
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import midas.core.{HostMemChannelKey, HostMemIdSpaceKey, HostMemNumChannels}

// Original FPGATop's AXI4Xbar/default-buffer chain and physical-ID guard.
// The target parameters are the retained QuadChannelRocket host constructors:
// four complete four-bit ID spaces with one in-flight transaction per ID.
class HostMemoryIDCapacityReference(count: Int)(implicit p: Parameters) extends LazyModule {
  require(count >= 1 && count <= 4 && p(HostMemIdSpaceKey).isEmpty)
  val channel = p(HostMemChannelKey)
  val load = AXI4MasterNode(Seq(AXI4MasterPortParameters(masters = Seq(
    AXI4MasterParameters(name = "Host LoadMem Unit", id = IdRange(0, 1))))))
  val targets = Seq.tabulate(count) { i =>
    AXI4MasterNode(Seq(AXI4MasterPortParameters(masters = Seq(
      AXI4MasterParameters(name = s"fased-$i", id = IdRange(0, 16),
        aligned = true, maxFlight = Some(1))))))
  }
  val xbar = AXI4Xbar()
  val memory = Seq.tabulate(p(HostMemNumChannels)) { i =>
    AXI4SlaveNode(Seq(AXI4SlavePortParameters(
      slaves = Seq(AXI4SlaveParameters(
        address = Seq(AddressSet(BigInt(i) * channel.size, channel.size - 1)),
        regionType = RegionType.UNCACHED, executable = false,
        supportsWrite = TransferSizes(1, channel.maxXferBytes),
        supportsRead = TransferSizes(1, channel.maxXferBytes), interleavedId = Some(0))),
      beatBytes = channel.beatBytes)))
  }
  memory.foreach(n => n := AXI4Buffer() := xbar)
  xbar := load
  targets.foreach(n => xbar := n)
  lazy val module = new LazyModuleImp(this) {
    val loadmem = IO(Flipped(new AXI4Bundle(load.out.head._1.params)))
    load.out.head._1 <> loadmem
    targets.zipWithIndex.foreach { case (node, i) =>
      val port = IO(Flipped(new AXI4Bundle(node.out.head._1.params))).suggestName(s"target_$i")
      node.out.head._1 <> port
    }
    val mem = IO(Vec(memory.size, new AXI4Bundle(channel.axi4BundleParams)))
    (mem zip memory.map(_.in.head._1)).foreach { case (io, bundle) =>
      println(s"Host ID capacity: targets=$count required=${bundle.params.idBits} available=${channel.idBits} reuse=${p(HostMemIdSpaceKey)}")
      require(
        bundle.params.idBits <= p(HostMemChannelKey).idBits,
        s"""| Required memory channel ID bits exceeds that present on host.
            | Required: ${bundle.params.idBits} Available: ${p(HostMemChannelKey).idBits}
            | Enable host ID reuse with the HostMemIdSpaceKey""".stripMargin,
      )
      io <> bundle
    }
  }
}

object GenerateHostMemoryIDCapacityReference extends App {
  require(args.length == 2)
  implicit val p: Parameters = new firesim.configs.BaseXilinxVCU118Config().toInstance
  (new ChiselStage).emitChirrtl(LazyModule(new HostMemoryIDCapacityReference(args(1).toInt)).module,
    Array("--target-dir", args(0)))
}
