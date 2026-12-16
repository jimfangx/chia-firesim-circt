// See LICENSE for license details.
package configmatrix

import chisel3._
import org.chipsalliance.cde.config.{Config, Parameters}
import freechips.rocketchip.diplomacy.LazyModule
import freechips.rocketchip.devices.debug.{Debug, DebugModuleKey}
import freechips.rocketchip.subsystem._
import freechips.rocketchip.system.ExampleRocketSystem
import freechips.rocketchip.util.AsyncResetReg
import firesim.lib.bridges.{CompleteConfig, FASEDBridge, PeekPokeBridge,
  RationalClockBridge, ResetPulseBridge, ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firesim.lib.nasti.{NastiIO, NastiParameters}
import firechip.bridgestubs.DMIBridge
import firechip.chip.{AXI4NastiAssigner, CreateAXI4EdgeSummary}

// Keep the original debug module and protocol. Only replace its implementation
// clock gate with a continuously running clock, as in FireSim's standard tweaks.
class WithLibraryFireSimClocking extends Config((site, here, up) => {
  case DebugModuleKey => up(DebugModuleKey, site).map(_.copy(clockGate = false))
})

// Chisel permits different bundle shapes to share a BlackBox desiredName.
// FIRRTL correctly rejects those ambiguous Verilog declarations. Specialize
// only the bridge declaration name, retaining its exact target ABI/constructor.
class LibraryFASEDBridge(cfg: CompleteConfig) extends FASEDBridge(cfg) {
  override def desiredName = s"LibraryFASEDBridge_${cfg.axi4Widths.dataBits}_${cfg.axi4Widths.addrBits}_${cfg.axi4Widths.idBits}"
}
object LibraryFASEDBridge {
  def apply(clock: Clock, axi4: NastiIO, reset: Bool, cfg: CompleteConfig): Unit = {
    val bridge = Module(new LibraryFASEDBridge(cfg))
    bridge.io.clock := clock
    bridge.io.reset := reset
    bridge.io.axi4 <> axi4
  }
}

/** Original ExampleRocketSystem with FireSim bridges replacing TestHarness IO.
  * Unlike Chipyard AbstractConfig, this adds no buses, devices or PRCI registers.
  * The original TestHarness drives every exported clock from the same clock;
  * preserve that relationship, the interrupt/slave tieoffs and debug ndreset.
  */
class LibraryRocketHarness(implicit val p: Parameters) extends RawModule {
  val clockBridge = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val targetClock = clockBridge.io.clocks.head
  val resetBridge = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  resetBridge.io.clock := targetClock
  val targetReset = resetBridge.io.reset
  val unused = WireInit(false.B)
  PeekPokeBridge(targetClock, unused)
  midas.targetutils.GlobalResetCondition(targetReset)

  val system = LazyModule(new ExampleRocketSystem)
  val dut = withClockAndReset(targetClock, targetReset) { Module(system.module) }
  val ndreset = withClockAndReset(targetClock, targetReset) {
    system.debug.map(d => AsyncResetReg(d.ndreset)).getOrElse(false.B)
  }
  val systemReset = targetReset || ndreset.asBool
  require(system.io_clocks.isDefined, "Original library harness requires exported system clocks")
  system.io_clocks.get.elements.values.foreach { bundle =>
    bundle.clock := targetClock
    bundle.reset := systemReset
  }
  dut.dontTouchPorts()
  dut.tieOffInterrupts()

  system.mem_axi4.zipWithIndex.foreach { case (port, index) =>
    val params = NastiParameters(port.r.bits.data.getWidth,
      port.ar.bits.addr.getWidth, port.ar.bits.id.getWidth)
    val nasti = Wire(new NastiIO(params))
    AXI4NastiAssigner.toNasti(nasti, port)
    LibraryFASEDBridge(targetClock, nasti, targetReset,
      CompleteConfig(params, Some(CreateAXI4EdgeSummary(system.memAXI4Node.edges.in(index))),
        Some("MainMemory_0")))
  }
  system.mmio_axi4.zipWithIndex.foreach { case (port, index) =>
    val params = NastiParameters(port.r.bits.data.getWidth,
      port.ar.bits.addr.getWidth, port.ar.bits.id.getWidth)
    val nasti = Wire(new NastiIO(params))
    AXI4NastiAssigner.toNasti(nasti, port)
    LibraryFASEDBridge(targetClock, nasti, targetReset,
      CompleteConfig(params, Some(CreateAXI4EdgeSummary(system.mmioAXI4Node.edges.in(index))),
        Some(s"ExternalMMIO_$index")))
  }
  system.l2_frontend_bus_axi4.foreach { port =>
    port.ar.valid := false.B; port.ar.bits := DontCare
    port.aw.valid := false.B; port.aw.bits := DontCare
    port.w.valid := false.B; port.w.bits := DontCare
    port.r.ready := false.B; port.b.ready := false.B
  }
  system.resetctrl.foreach(_.hartIsInReset.foreach(_ := targetReset))
  system.psd.psd.foreach(psd => psd := 0.U.asTypeOf(psd))
  system.debug.foreach { debug =>
    require(debug.systemjtag.isEmpty && debug.apb.isEmpty,
      "LibraryRocketHarness currently requires DMI debug; JTAG/APB need their own bridge adaptation")
    debug.clockeddmi.foreach { dmi =>
      DMIBridge(targetClock, dmi, Option.when(p(ExtMem).isDefined)("MainMemory_0"),
        targetReset, dmi.dmi.req.bits.addr.getWidth)
    }
    debug.disableDebug.foreach(_ := false.B)
    require(debug.extTrigger.isEmpty, "External debug triggers need bridge adaptation")
  }
  Debug.connectDebugClockAndReset(system.debug, targetClock)
}
