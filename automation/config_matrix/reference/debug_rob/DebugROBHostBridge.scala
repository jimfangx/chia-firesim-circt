package configmatrix

import chisel3._
import chisel3.util.Cat
import chisel3.util.experimental.BoringUtils
import org.chipsalliance.cde.config.{Config, Field, Parameters}
import freechips.rocketchip.rocket.{TracedInstruction, WidenedTracedInstruction}
import freechips.rocketchip.util.ElaborationArtefacts
import chipyard.harness.{HarnessBinders, MultiChipIdx}
import chipyard.iobinders.TracePort
import firechip.chip.{FireSim, FireSimGPIOBridgeEnabled}

case object SourceDebugROBEnabled extends Field[Boolean](false)
case class DebugROBExport(kind: String, index: Int, chip: Int, request: UInt,
                          response: Option[UInt], clock: Clock)
object SourceDebugROBExports {
  private val exports = scala.collection.mutable.ArrayBuffer[DebugROBExport]()
  def add(kind: String, chip: Int, request: UInt, response: Option[UInt], clock: Clock): Unit = {
    exports += DebugROBExport(kind, exports.size, chip, request, response, clock)
  }
  def take(chip: Int): Seq[DebugROBExport] = {
    val result = exports.filter(_.chip == chip).toVector
    exports --= result
    result
  }
}
object DebugROBBits {
  val traceWidth = 774
  def trace(value: WidenedTracedInstruction): UInt =
    Cat(value.wdata, value.tval, value.cause, value.interrupt, value.exception,
        value.priv, value.insn, value.iaddr, value.valid)
  def assign(value: WidenedTracedInstruction, packed: UInt): Unit = {
    value.valid := packed(0)
    value.iaddr := packed(64, 1)
    value.insn := packed(128, 65)
    value.priv := packed(131, 129)
    value.exception := packed(132)
    value.interrupt := packed(133)
    value.cause := packed(197, 134)
    value.tval := packed(261, 198)
    value.wdata := packed(773, 262)
  }
  // The host compares consecutive samples, so no initial parity is assumed.
  // Target reset must not erase event history or the original C++ queues.
  def tick(clock: Clock): Bool = withClockAndReset(clock, false.B) {
    val parity = Reg(Bool())
    parity := !parity
    parity
  }
  def capture(clock: Clock, bits: UInt): UInt = withClockAndReset(clock, false.B) { RegNext(bits) }
}
class SourceDebugROBPushTrace(chip: Int) extends RawModule {
  val io = IO(new Bundle {
    val clock = Input(Clock()); val reset = Input(Bool()); val hartid = Input(UInt(32.W))
    val should_wb = Input(Bool()); val has_wb = Input(Bool()); val wb_tag = Input(UInt(64.W))
    val trace = Input(new WidenedTracedInstruction)
  })
  val payload = Cat(DebugROBBits.trace(io.trace), io.wb_tag, io.has_wb, io.should_wb, io.hartid, io.reset)
  val request = Wire(Output(UInt(874.W)))
  request := Cat(DebugROBBits.tick(io.clock), DebugROBBits.capture(io.clock, payload))
  SourceDebugROBExports.add("push_trace", chip, request, None, io.clock)
}
class SourceDebugROBPushWb(chip: Int) extends RawModule {
  val io = IO(new Bundle {
    val clock = Input(Clock()); val reset = Input(Bool()); val hartid = Input(UInt(32.W))
    val valid = Input(Bool()); val wb_tag = Input(UInt(64.W)); val wb_data = Input(UInt(512.W))
  })
  val payload = Cat(io.wb_data, io.wb_tag, io.valid, io.hartid, io.reset)
  val request = Wire(Output(UInt(611.W)))
  request := Cat(DebugROBBits.tick(io.clock), DebugROBBits.capture(io.clock, payload))
  SourceDebugROBExports.add("push_wb", chip, request, None, io.clock)
}
class SourceDebugROBPopTrace(chip: Int) extends RawModule {
  val io = IO(new Bundle {
    val clock = Input(Clock()); val reset = Input(Bool()); val hartid = Input(UInt(32.W))
    val trace = Output(new WidenedTracedInstruction)
  })
  val response = Wire(Input(UInt(DebugROBBits.traceWidth.W)))
  val request = Wire(Output(UInt(34.W)))
  request := Cat(DebugROBBits.tick(io.clock), io.hartid, io.reset)
  DebugROBBits.assign(io.trace, DebugROBBits.capture(io.clock, response))
  SourceDebugROBExports.add("pop_trace", chip, request, Some(response), io.clock)
}
object SourceDebugROBHardware {
  def pushTrace(clock: Clock, reset: Reset, hartid: UInt, trace: TracedInstruction,
                should_wb: Bool, has_wb: Bool, tag: UInt)(implicit p: Parameters): Unit = {
    val m = Module(new SourceDebugROBPushTrace(p(MultiChipIdx)))
    m.io.clock := clock; m.io.reset := reset; m.io.hartid := hartid
    m.io.should_wb := should_wb; m.io.has_wb := has_wb; m.io.wb_tag := tag; m.io.trace := trace
  }
  def pushWb(clock: Clock, reset: Reset, hartid: UInt, valid: Bool, tag: UInt, data: UInt)(implicit p: Parameters): Unit = {
    val m = Module(new SourceDebugROBPushWb(p(MultiChipIdx)))
    m.io.clock := clock; m.io.reset := reset; m.io.hartid := hartid
    m.io.valid := valid; m.io.wb_tag := tag; m.io.wb_data := data
  }
  def popTrace(clock: Clock, reset: Reset, hartid: UInt)(implicit p: Parameters): TracedInstruction = {
    val m = Module(new SourceDebugROBPopTrace(p(MultiChipIdx)))
    m.io.clock := clock; m.io.reset := reset; m.io.hartid := hartid
    val result = Wire(new TracedInstruction); result := m.io.trace; result
  }
}
class WithSourceDebugROBHostBridge extends Config((site, here, up) => {
  case SourceDebugROBEnabled => true
  case FireSimGPIOBridgeEnabled => true
  case HarnessBinders => ({
    case tuple @ (th: FireSim, port: TracePort, chipId: Int) =>
      up(HarnessBinders).apply(tuple)
      val exports = SourceDebugROBExports.take(chipId)
      require(exports.nonEmpty, "Source DebugROB adapter requires original DebugROB instances")
      val entries = exports.map { e =>
        val name = s"chip_${chipId}_debugrob_${e.index}_${e.kind}"
        val request = Wire(Output(UInt(e.request.getWidth.W)))
        BoringUtils.bore(e.request, Seq(request))
        th.registerPeekPokeSignal(name + "_request", request)
        e.response.foreach { sink =>
          val response = Wire(Input(UInt(sink.getWidth.W)))
          BoringUtils.bore(response, Seq(sink))
          th.registerPeekPokeSignal(name + "_response", response)
        }
        val response = e.response.map(_ => "\"" + name + "_response\"").getOrElse("null")
        () => s"""{"kind":"${e.kind}","index":${e.index},"request":"${name}_request","request_width":${e.request.getWidth},"response":$response,"response_width":${e.response.map(_.getWidth).getOrElse(0)},"clock":"${e.clock.toAbsoluteTarget.serialize}"}"""
      }
      ElaborationArtefacts.add(s"chip_${chipId}.debugrob.json",
        s"""{"schema":1,"trace_width":774,"step_clock":"fastest_reference","requires_source_backend":true,"requires_step_one_coordinator":true,"endpoints":[${entries.map(_()).mkString(",") }]}""")
  }: chipyard.harness.HarnessBinderFunction) orElse up(HarnessBinders)
})
