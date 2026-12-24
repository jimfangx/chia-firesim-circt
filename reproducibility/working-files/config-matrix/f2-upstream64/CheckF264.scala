import midas._
import midas.core._
import midas.widgets.CtrlNastiKey
import firesim.configs._
object CheckF264 extends App {
  val cases = Seq("BaseF2Config" -> new BaseF2Config,
                  "DefaultF2Config" -> new firesim.configs.DefaultF2Config)
  val geometries = cases.map { case (name, config) =>
    val p = config.toInstance
    val h = p(HostMemChannelKey); val c = p(CtrlNastiKey)
    val cpu = p(CPUManagedAXI4Key).get; val fpga = p(FPGAManagedAXI4Key).get
    require(h.size == (BigInt(1) << 36) && h.beatBytes == 8 && h.idBits == 16)
    require(p(HostMemNumChannels) == 1 && !p(F1ShimHasQSFPPorts))
    require(p(F1ShimHasPCIMPorts) && p(HasDMAChannel))
    require(c.addrBits == 32 && c.dataBits == 32 && c.idBits == 12)
    require(cpu.addrBits == 64 && cpu.dataBits == 512 && cpu.idBits == 16)
    require(fpga.size == (BigInt(1) << 64) && fpga.dataBits == 512 && fpga.idBits == 6)
    require(!p(SynthAsserts) && !p(SynthPrints))
    require(p(PreLinkCircuitPath).contains("firesim_top"))
    require(p(PostLinkCircuitPath).contains("WRAPPER/CL/firesim_top"))
    ujson.Obj("config" -> name, "host_memory_bytes" -> h.size.toLong,
      "host_address_bits" -> 36, "host_data_bits" -> 64, "host_id_bits" -> 16,
      "host_channels" -> 1, "cpu_data_bits" -> cpu.dataBits,
      "cpu_id_bits" -> cpu.idBits, "ctrl_address_bits" -> c.addrBits,
      "pcim" -> true, "pcim_id_bits" -> fpga.idBits, "qsfp" -> false,
      "synth_asserts" -> p(SynthAsserts), "synth_prints" -> p(SynthPrints))
  }
  // F1 and U250 retain their original channel capacities.
  require(new BaseF1Config().toInstance(HostMemChannelKey).size == (BigInt(1) << 34))
  require(new BaseXilinxAlveoU250Config().toInstance(HostMemChannelKey).size == (BigInt(1) << 34))
  println(ujson.write(ujson.Obj("passed" -> true, "geometries" -> ujson.Arr.from(geometries))))
}
