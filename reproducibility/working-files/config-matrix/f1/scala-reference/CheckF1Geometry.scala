import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
object CheckF1Geometry extends App {
  val p=new firesim.configs.BaseF1Config().toInstance
  val h=p(HostMemChannelKey);val cpu=p(CPUManagedAXI4Key).get;val c=p(CtrlNastiKey)
  require(h.size==(BigInt(1)<<34) && h.beatBytes==8 && h.idBits==16)
  require(p(HostMemNumChannels)==4 && !p(F1ShimHasQSFPPorts) && p(HostMemIdSpaceKey).isEmpty)
  require(p(F1ShimHasPCIMPorts))
  val fpga=p(FPGAManagedAXI4Key).get
  require(fpga.size==(BigInt(1)<<64) && fpga.dataBits==512 && fpga.idBits==6)
  require(cpu.addrBits==64 && cpu.dataBits==512 && cpu.idBits==16)
  require(c.addrBits==25 && c.dataBits==32 && c.idBits==12)
  require(p(PreLinkCircuitPath).contains("firesim_top"))
  require(p(PostLinkCircuitPath).contains("WRAPPER_INST/CL/firesim_top"))
  println("BaseF1: four16GiB channels; physical address34/data64/IDs16; CPU64/512/16; ctrl25/32/12; no QSFP; physical PCIM64/512/6; no host ID-space reindexing")
}
