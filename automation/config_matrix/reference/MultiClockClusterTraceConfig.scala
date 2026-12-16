package circtreference

import org.chipsalliance.cde.config.Config

// Distinct tile rates expose an incorrect association between a tile's trace
// data and its PRCI clock, which equal-frequency hierarchy tests cannot detect.
class MultiClockMixedClusterTraceConfig extends Config(
  new chipyard.config.WithTileFrequency(125.0, Some(0)) ++
  new chipyard.config.WithTileFrequency(250.0, Some(1)) ++
  new chipyard.config.WithTileFrequency(500.0, Some(2)) ++
  new freechips.rocketchip.rocket.WithRationalCDCs ++
  new MixedClusterTraceConfig)
