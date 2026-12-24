package configmatrix

import chipyard.harness.MultiChipParameters
import freechips.rocketchip.subsystem.WithExtMemSize
import org.chipsalliance.cde.config.Config

// Fit the four independent Supernode apertures into Nitefury's 1 GiB.
class WithQuarterGiBPerSupernodeChip extends Config((site, here, up) => {
  case key: MultiChipParameters =>
    new WithExtMemSize(1L << 28) ++ up(key)
})
