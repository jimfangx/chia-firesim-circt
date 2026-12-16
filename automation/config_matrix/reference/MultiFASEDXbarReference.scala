import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import org.chipsalliance.diplomacy.lazymodule.{LazyModule, LazyModuleImp}
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._

// The original FPGATop crossbar at its post-translation, post-conversion cuts.
// Inputs follow the already-sorted region/bridge connection order. The primary
// crossbar, AXI buffer and round-robin policy are recompiled from source.
class MultiFASEDXbarReference(count:Int,channels:Int)(implicit p:Parameters) extends LazyModule {
  val ids=Seq(4,7,1,3)
  val flights=Seq(1,2,7,8)
  val load=AXI4MasterNode(Seq(AXI4MasterPortParameters(masters=Seq(
    AXI4MasterParameters(name="Host LoadMem Unit",id=IdRange(0,1))))))
  val targets=Seq.tabulate(count){i=>AXI4MasterNode(Seq(AXI4MasterPortParameters(masters=Seq(
    AXI4MasterParameters(name=s"fased-$i",id=IdRange(0,1<<ids(i%4)),aligned=true,maxFlight=Some(flights(i%4)))))))}
  val xbar=AXI4Xbar()
  val memory=Seq.tabulate(channels){i=>AXI4SlaveNode(Seq(AXI4SlavePortParameters(
    slaves=Seq(AXI4SlaveParameters(address=Seq(AddressSet(BigInt(i)<<34,(BigInt(1)<<34)-1)),
      regionType=RegionType.UNCACHED,executable=false,supportsWrite=TransferSizes(1,256),
      supportsRead=TransferSizes(1,256),interleavedId=Some(0))),beatBytes=8)))}
  memory.foreach(n=>n := AXI4Buffer() := xbar)
  xbar := load
  targets.foreach(n=>xbar := n)
  lazy val module=new LazyModuleImp(this) {
    val loadmem=IO(Flipped(new AXI4Bundle(load.out.head._1.params))).suggestName("loadmem")
    load.out.head._1 <> loadmem
    targets.zipWithIndex.foreach{case (node,i)=>
      val port=IO(Flipped(new AXI4Bundle(node.out.head._1.params))).suggestName(s"target_$i")
      node.out.head._1 <> port
    }
    val mem=IO(Vec(channels,new AXI4Bundle(AXI4BundleParameters(addrBits=34,dataBits=64,idBits=16)))).suggestName("mem")
    (mem zip memory.map(_.in.head._1)).foreach{case(io,bundle)=>io <> bundle}
  }
}
object GenerateMultiFASEDXbarReference extends App {
  implicit val p:Parameters=Parameters.empty
  val text=(new ChiselStage).emitChirrtl(LazyModule(new MultiFASEDXbarReference(args(1).toInt,args(2).toInt)).module,
    Array("--target-dir",args(0)+"-stage"))
  java.nio.file.Files.write(java.nio.file.Paths.get(args(0)),text.getBytes(java.nio.charset.StandardCharsets.UTF_8))
}
