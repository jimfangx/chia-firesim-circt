// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Parameters
import firesim.lib.bridges.{AddressSet, AXI4EdgeSummary, CompleteConfig,
  FASEDBridge, PeekPokeBridge, RationalClockBridge, ResetPulseBridge,
  ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firesim.lib.nasti.{NastiIO, NastiParameters}

// Independent 256-MiB control, including the 1-GiB Nitefury platform. The
// 28-bit counter wraps within its declared region; the 4-GiB fixture is retained.
class SmallBoundedDirectBridgeResetTarget extends Module {
  val axi = IO(new NastiIO(NastiParameters(64, 28, 4)))
  val address = RegInit(0.U(28.W))
  axi.aw.valid := false.B; axi.aw.bits := 0.U.asTypeOf(axi.aw.bits)
  axi.w.valid := false.B; axi.w.bits := 0.U.asTypeOf(axi.w.bits)
  axi.b.ready := true.B; axi.r.ready := true.B
  axi.ar.valid := !reset.asBool; axi.ar.bits := 0.U.asTypeOf(axi.ar.bits)
  axi.ar.bits.addr := address; axi.ar.bits.size := 3.U; axi.ar.bits.burst := 1.U
  when (axi.ar.fire) { address := address + 8.U }
}
class SmallBoundedDirectBridgeResetHarness(implicit val p: Parameters) extends RawModule {
  val clocks = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val clock = clocks.io.clocks.head
  val pulse = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  pulse.io.clock := clock
  val reset = pulse.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(clock, unused)
  midas.targetutils.GlobalResetCondition(reset)
  val target = withClockAndReset(clock, reset) { Module(new SmallBoundedDirectBridgeResetTarget) }
  FASEDBridge(clock, target.axi, reset, CompleteConfig(NastiParameters(64, 28, 4),
    Some(AXI4EdgeSummary(8, 8, Some(16), Some(16),
      Seq(AddressSet(BigInt(0), (BigInt(1) << 28) - 1)))), Some("MainMemory_0")))
}
