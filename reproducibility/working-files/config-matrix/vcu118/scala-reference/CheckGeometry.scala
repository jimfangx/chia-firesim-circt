import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
object CheckGeometry extends App {
  val p=new firesim.configs.BaseXilinxVCU118Config().toInstance
  val h=p(HostMemChannelKey);val cpu=p(CPUManagedAXI4Key).get;val c=p(CtrlNastiKey)
  require(h.size==(BigInt(1)<<31) && h.beatBytes==8 && h.idBits==6)
  require(p(HostMemNumChannels)==2 && !p(F1ShimHasQSFPPorts) && p(HostMemIdSpaceKey).isEmpty)
  require(cpu.addrBits==64 && cpu.dataBits==512 && cpu.idBits==4)
  require(c.addrBits==25 && c.dataBits==32 && c.idBits==12)
  require(p(PreLinkCircuitPath).contains("partition/firesim_top"))
  require(p(PostLinkCircuitPath).contains("partition_wrapper/partition/firesim_top"))
  println("VCU118: two2GiB channels; physical address31/data64/IDs6; aggregate address32; CPU64/512/4; ctrl25/32/12; no QSFP; no ID-space reindexing")
}
