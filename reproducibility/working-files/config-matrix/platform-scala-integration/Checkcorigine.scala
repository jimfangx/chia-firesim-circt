import firesim.lib.nasti._
import midas.widgets.CtrlNastiKey
import midas._
import midas.core._
import firesim.configs._
object Checkcorigine extends App {
  val p = new BaseCorigineMimicTurboGTConfig().toInstance
  val h=p(HostMemChannelKey); val c=p(CtrlNastiKey); val cpu=p(CPUManagedAXI4Key).get
  require(h.size==(BigInt(1)<<33) && h.beatBytes==8 && h.idBits==16)
  require(p(HostMemNumChannels)==1 && p(F1ShimHasQSFPPorts))
  require(c.addrBits==25 && c.dataBits==32 && c.idBits==12)
  require(cpu.addrBits==64 && cpu.dataBits==512 && cpu.idBits==16)
  require(p(PreLinkCircuitPath).contains("firesim_top") && p(PostLinkCircuitPath).contains("firesim_top"))
  require(p(DramOrganizationKey).dramSize==(BigInt(1)<<33))
  val d=(new FRFCFS16GBQuadRankLLC4MB ++ new BaseCorigineMimicTurboGTConfig)
  require(d(DramOrganizationKey).dramSize==(BigInt(1)<<34))
  println("Corigine: host=8GiB, channels=1, beat=8B, hostID=16, PCIS=512/16, ctrl=32/25/12, QSFP=true, paths=firesim_top; base DRAM=8GiB, explicit FRFCFS16GB override=16GiB")
}
