import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
import firesim.configs._
object CheckGeometry extends App {
  val p=new BaseXilinxAlveoV80Config().toInstance
  val h=p(HostMemChannelKey);val c=p(CtrlNastiKey);val cpu=p(CPUManagedAXI4Key).get
  require(h.size==(BigInt(1)<<35) && h.beatBytes==8 && h.idBits==16)
  require(p(HostMemNumChannels)==1 && !p(F1ShimHasQSFPPorts))
  require(c.addrBits==25 && c.dataBits==32 && c.idBits==12)
  require(cpu.addrBits==64 && cpu.dataBits==512 && cpu.idBits==6)
  require(p(PreLinkCircuitPath).contains("firesim_top") && p(PostLinkCircuitPath).contains("firesim_top"))
  println("V80: host=32GiB/one channel/64-bit data/16-bit IDs; PCIS=64/512/6; control=25/32/12; QSFP=false; paths=firesim_top")
}
