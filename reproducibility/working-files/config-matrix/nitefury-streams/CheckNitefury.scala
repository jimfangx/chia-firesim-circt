import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
import firesim.configs._
object CheckNitefury extends App {
  val p=new BaseNitefuryConfig().toInstance
  val h=p(HostMemChannelKey);val c=p(CtrlNastiKey);val cpu=p(CPUManagedAXI4Key).get
  require(h.size==(BigInt(1)<<30) && h.beatBytes==8 && h.idBits==16)
  require(p(HostMemNumChannels)==1 && !p(F1ShimHasQSFPPorts))
  require(c.addrBits==25 && c.dataBits==32 && c.idBits==12)
  require(cpu.addrBits==64 && cpu.dataBits==128 && cpu.idBits==4)
  require(p(HasDMAChannel) && p(FPGAManagedAXI4Key).isEmpty)
  require(p(PreLinkCircuitPath).contains("firesim_top"))
  require(p(PostLinkCircuitPath).contains("Top_i/firesim_wrapper_0/inst/firesim_top"))
  println(ujson.write(ujson.Obj("passed"->true,"host_memory_bytes"->1073741824,"host_data_bits"->64,"host_id_bits"->16,"host_channels"->1,"cpu_data_bits"->128,"cpu_id_bits"->4,"cpu_address_bits"->64,"ctrl_address_bits"->25,"ctrl_data_bits"->32,"ctrl_id_bits"->12,"qsfp"->false,"pre_link_path"->p(PreLinkCircuitPath).get,"post_link_path"->p(PostLinkCircuitPath).get)))
}
