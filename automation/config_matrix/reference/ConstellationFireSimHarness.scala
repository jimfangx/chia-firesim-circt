// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Parameters
import constellation.test.HasSuccessIO
import firesim.lib.bridges.{PeekPokeBridge, RationalClockBridge, ResetPulseBridge,
  ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firechip.bridgestubs.GroundTestBridge

/** Wrap the original standalone test harness without changing its traffic,
  * topology, checks, success reduction, or internal clock/reset connections.
  * The source tests have one externally supplied clock and no absolute clock
  * frequency. Preserve that single clock domain with a 1:1 rational bridge.
  * GroundTestBridge exposes exactly the original harness success signal.
  */
abstract class ConstellationFireSimHarness(
    generate: Parameters => Module with HasSuccessIO)(implicit val p: Parameters)
    extends RawModule {
  val clockBridge = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val targetClock = clockBridge.io.clocks.head
  val resetBridge = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  resetBridge.io.clock := targetClock
  val targetReset = resetBridge.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(targetClock, unused)
  midas.targetutils.GlobalResetCondition(targetReset)

  val dut = withClockAndReset(targetClock, targetReset) { Module(generate(p)) }
  GroundTestBridge(targetClock, dut.io.success)
}

class NativeNoCFireSimHarness(implicit p: Parameters)
    extends ConstellationFireSimHarness(q => new constellation.test.TestHarness()(q)
      with RequireSyncReset { override def desiredName = "TestHarness" })

class TLNoCFireSimHarness(implicit p: Parameters)
    extends ConstellationFireSimHarness(q => new constellation.test.TLTestHarness()(q)
      with RequireSyncReset { override def desiredName = "TLTestHarness" })

class AXI4NoCFireSimHarness(implicit p: Parameters)
    extends ConstellationFireSimHarness(q => new constellation.test.AXI4TestHarness()(q)
      with RequireSyncReset { override def desiredName = "AXI4TestHarness" })
