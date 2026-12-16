package circtreference

import org.chipsalliance.cde.config.Config
import chipyard.harness.{MultiChipNChips, MultiChipParameters, MultiHarnessBinders,
  MultiHarnessBoundPorts}
import freechips.rocketchip.subsystem.{ExtMem, InSubsystem, TilesLocated,
  SystemBusKey, PeripheryBusKey, MemoryBusKey, ControlBusKey}
import sifive.blocks.devices.uart.PeripheryUARTKey
import testchipip.serdes.SerialTLKey

// Check the adaptation independently of elaboration and compiler success.
object MultiChipParameterCheck extends App {
  val expected = Map(
    "chipyard.MultiSimSymmetricChipletRocketConfig" -> Seq(1, 1),
    "chipyard.MultiSimMultiLinkSymmetricChipletRocketConfig" -> Seq(2, 2),
    "chipyard.MultiSimLLCChipletRocketConfig" -> Seq(1, 1),
    "chipyard.TripleChipletConfig" -> Seq(2, 1, 1))
  args.foreach { name =>
    val original = Class.forName(name).getConstructor().newInstance().asInstanceOf[Config]
    val adapted = new Config(
      new firechip.chip.WithFireSimMultiChipAdapters ++
      new firechip.chip.WithDefaultFireSimBridges ++
      new firechip.chip.WithMinimalFireSimDesignTweaks ++
      new chipyard.config.WithTraceIO ++ original)
    val reservations = expected(name)
    require(original(MultiChipNChips).contains(reservations.size))
    require(adapted(MultiChipNChips) == original(MultiChipNChips))
    reservations.zipWithIndex.foreach { case (count, id) =>
      val before = original(MultiChipParameters(id))
      val after = adapted(MultiChipParameters(id))
      require(after(MultiHarnessBoundPorts).size == count)
      require(after(ExtMem) == before(ExtMem), s"$name chip $id memory changed")
      require(after(TilesLocated(InSubsystem)) == before(TilesLocated(InSubsystem)),
        s"$name chip $id tiles changed")
      require(after(PeripheryUARTKey) == before(PeripheryUARTKey))
      require(after(SerialTLKey) == before(SerialTLKey))
      require(after(SystemBusKey).dtsFrequency == before(SystemBusKey).dtsFrequency)
      require(after(PeripheryBusKey).dtsFrequency == before(PeripheryBusKey).dtsFrequency)
      require(after(MemoryBusKey).dtsFrequency == before(MemoryBusKey).dtsFrequency)
      require(after(ControlBusKey).dtsFrequency == before(ControlBusKey).dtsFrequency)
    }
    for (i <- reservations.indices; j <- reservations.indices if i != j)
      require(adapted(MultiHarnessBinders(i, j)).size == original(MultiHarnessBinders(i, j)).size)
    println(s"$name chips=${reservations.size} reserved=${reservations.mkString(",")}")
  }
}
