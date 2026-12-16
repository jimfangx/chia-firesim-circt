// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Parameters
import firesim.lib.bridges.{CompleteConfig, FASEDBridge, PeekPokeBridge,
  RationalClockBridge, ResetPulseBridge, ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firesim.lib.nasti.{NastiIO, NastiParameters}

// Small regression fixture for a bridge-to-bridge reset with real model state.
// No DMI bridge or library-system topology participates in this failure.
class DirectBridgeResetTarget extends Module {
  val axi = IO(new NastiIO(NastiParameters(64, 32, 4)))
  val address = RegInit("h80000000".U(32.W))
  axi.aw.valid := false.B
  axi.aw.bits := 0.U.asTypeOf(axi.aw.bits)
  axi.w.valid := false.B
  axi.w.bits := 0.U.asTypeOf(axi.w.bits)
  axi.b.ready := true.B
  axi.ar.valid := !reset.asBool
  axi.ar.bits := 0.U.asTypeOf(axi.ar.bits)
  axi.ar.bits.addr := address
  axi.ar.bits.size := 3.U
  axi.ar.bits.burst := 1.U
  axi.r.ready := true.B
  when (axi.ar.fire) { address := address + 8.U }
}

class DirectBridgeResetHarness(implicit val p: Parameters) extends RawModule {
  val clocks = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val clock = clocks.io.clocks.head
  val pulse = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  pulse.io.clock := clock
  val reset = pulse.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(clock, unused)
  midas.targetutils.GlobalResetCondition(reset)
  val target = withClockAndReset(clock, reset) { Module(new DirectBridgeResetTarget) }
  FASEDBridge(clock, target.axi, reset,
    CompleteConfig(NastiParameters(64, 32, 4), memoryRegionName = Some("MainMemory_0")))
}
