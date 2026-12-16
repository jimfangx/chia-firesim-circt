// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Parameters
import firesim.lib.bridges.{AddressSet, AXI4EdgeSummary, CompleteConfig,
  FASEDBridge, PeekPokeBridge, RationalClockBridge, ResetPulseBridge,
  ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firesim.lib.nasti.NastiParameters

// Additional full-compile control with explicit memory constraints. The
// original missing-edge fixture remains separate and continues to expose its
// default-address/default-geometry support gap.
class BoundedDirectBridgeResetHarness(implicit val p: Parameters) extends RawModule {
  val clocks = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val clock = clocks.io.clocks.head
  val pulse = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  pulse.io.clock := clock
  val reset = pulse.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(clock, unused)
  midas.targetutils.GlobalResetCondition(reset)
  val target = withClockAndReset(clock, reset) { Module(new DirectBridgeResetTarget) }
  FASEDBridge(clock, target.axi, reset, CompleteConfig(NastiParameters(64, 32, 4),
    Some(AXI4EdgeSummary(8, 8, Some(16), Some(16),
      Seq(AddressSet(BigInt(0), (BigInt(1) << 32) - 1)))),
    Some("MainMemory_0")))
}
