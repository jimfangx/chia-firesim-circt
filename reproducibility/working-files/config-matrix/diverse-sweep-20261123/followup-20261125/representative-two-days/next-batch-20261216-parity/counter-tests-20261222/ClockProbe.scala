package configmatrix
import org.chipsalliance.cde.config.Config
import chipyard.harness.MultiChipParameters
import chipyard.clocking.ClockNameMatchesAssignment

// For the adapted harness only. Use the bus frequency when the tile has no request.
class WithChipLikeTestClock extends ClockNameMatchesAssignment("tileClockGroup_rockettile_0", 500.0)
class WithTetheredTestClock extends Config((site, here, up) => {
  case key: MultiChipParameters if key.chipId == 0 =>
    new Config(new WithChipLikeTestClock ++ up(key))
})
