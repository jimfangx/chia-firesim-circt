package chipyard
import org.chipsalliance.cde.config.Config
import testchipip.serdes.SerialTLKey

// Supplemental targets retain Rocket's clocks, memory and other peripherals.
// Replicate its existing serial TileLink attachment to expose independent TSI
// hosts which all address the original target memory system.
class WithCIRCTSerialTLReplicas(count: Int) extends Config((site, here, up) => {
  case SerialTLKey =>
    val original = up(SerialTLKey, site)
    require(original.size == 1 && count > 1)
    Seq.fill(count)(original.head)
})
class MultiTSI2RocketConfig extends Config(new WithCIRCTSerialTLReplicas(2) ++ new RocketConfig)
class MultiTSI4RocketConfig extends Config(new WithCIRCTSerialTLReplicas(4) ++ new RocketConfig)
