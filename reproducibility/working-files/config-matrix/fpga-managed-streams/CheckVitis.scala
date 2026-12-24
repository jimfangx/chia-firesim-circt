import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
import midas.platform.VitisConstants
import firesim.configs._
object CheckVitis extends App {
  val p = new BaseVitisConfig().toInstance
  val ctrl = p(CtrlNastiKey)
  val host = p(HostMemChannelKey)
  val dma = p(FPGAManagedAXI4Key).get
  require(p(CPUManagedAXI4Key).isEmpty)
  require(ctrl.addrBits == 12 && ctrl.dataBits == 32 && ctrl.idBits == 1)
  require(host.size == (BigInt(1) << 34) && host.beatBytes == 8 && host.idBits == 16)
  require(p(HostMemNumChannels) == 1)
  require(dma.size == (BigInt(1) << 22) && dma.dataBits == 512 && dma.idBits == 4)
  require(dma.axi4BundleParams.addrBits == 22)
  require(dma.writeTransferSizes.min == 64 && dma.writeTransferSizes.max == 4096)
  require(dma.readTransferSizes.min == 64 && dma.readTransferSizes.max == 4096)
  require(p(PreLinkCircuitPath).isEmpty && p(PostLinkCircuitPath).isEmpty)
  require(!p(F1ShimHasQSFPPorts) && !p(F1ShimHasPCIMPorts))
  require(VitisConstants.axi4MAddressBits == 64 && VitisConstants.kernelDefaultFreqMHz == 300.0)
  require(VitisConstants.frequencyVariableName == "frequency")
  println(s"""{"ctrl_addr":${ctrl.addrBits},"ctrl_data":${ctrl.dataBits},"ctrl_id":${ctrl.idBits},"host_bytes":${host.size},"host_beat_bytes":${host.beatBytes},"host_id":${host.idBits},"memory_channels":${p(HostMemNumChannels)},"fpga_dma_bytes":${dma.size},"fpga_dma_addr":${dma.axi4BundleParams.addrBits},"fpga_dma_data":${dma.dataBits},"fpga_dma_id":${dma.idBits},"physical_memory_addr":${VitisConstants.axi4MAddressBits},"kernel_input_mhz":${VitisConstants.kernelDefaultFreqMHz},"cpu_managed":false,"qsfp":false,"pcim_p2p_mode":false}""")
}
