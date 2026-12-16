// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Parameters
import firesim.lib.bridges.{PeekPokeBridge, RationalClockBridge, ResetPulseBridge,
  ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firechip.bridgestubs.GroundTestBridge

/** Preserve the original Chipyard/Rocket Chip test harness, including its
  * complete UnitTestSuite, start sequencing, checks and finished reduction.
  * The original top has one external clock and no absolute frequency setting;
  * use a 1:1 bridge without changing test durations or internal derived clocks.
  */
class RocketUnitTestFireSimHarness(implicit val p: Parameters) extends RawModule {
  val clockBridge = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val targetClock = clockBridge.io.clocks.head
  val resetBridge = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  resetBridge.io.clock := targetClock
  val targetReset = resetBridge.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(targetClock, unused)
  midas.targetutils.GlobalResetCondition(targetReset)
  val dut = withClockAndReset(targetClock, targetReset) {
    Module(new chipyard.unittest.TestHarness()(p) with RequireSyncReset {
      override def desiredName = "TestHarness"
    })
  }
  GroundTestBridge(targetClock, dut.io.success)
}
