package configmatrix

import chisel3._
import chisel3.util.Cat
import chisel3.util.experimental.BoringUtils
import org.chipsalliance.cde.config.{Field, Parameters}
import freechips.rocketchip.util.ElaborationArtefacts
import firesim.lib.bridges.{PeekPokeBridge, RationalClockBridge, ResetPulseBridge,
  ResetPulseBridgeParameters}
import firesim.lib.bridgeutils.RationalClock
import firechip.bridgestubs.GroundTestBridge

case object SourceNoCEvalEnabled extends Field[Boolean](false)
class NoCEvalIngressIO extends Bundle {
  val clock = Input(Clock()); val reset = Input(Reset())
  val current_cycle = Input(UInt(64.W))
  val flit_out = new Bundle {
    val ready = Input(Bool()); val valid = Output(Bool())
    val head = Output(Bool()); val tail = Output(Bool())
    val egress_id = Output(UInt(64.W)); val unique_id = Output(UInt(64.W))
  }
}
class NoCEvalEgressIO extends Bundle {
  val clock = Input(Clock()); val reset = Input(Reset())
  val current_cycle = Input(UInt(64.W))
  val flit_in = new Bundle {
    val ready = Output(Bool()); val valid = Input(Bool())
    val head = Input(Bool()); val tail = Input(Bool())
    val ingress_id = Input(UInt(64.W)); val unique_id = Input(UInt(64.W))
  }
  val success = Output(Bool()); val fatal = Output(Bool())
}
trait NoCEvalIngressLike { val io: NoCEvalIngressIO }
trait NoCEvalEgressLike { val io: NoCEvalEgressIO }
case class NoCEvalExport(kind: String, id: Int, config: String,
                        request: UInt, response: UInt, clock: Clock)
object SourceNoCEvalExports {
  private val entries = scala.collection.mutable.ArrayBuffer[NoCEvalExport]()
  def add(e: NoCEvalExport): Unit = { entries += e }
  def take(): Seq[NoCEvalExport] = { val result = entries.toVector; entries.clear(); result }
  def quote(value: String): String = "\"" + value.flatMap {
    case '"' => "\\\""
    case '\\' => "\\\\"
    case '\n' => "\\n"
    case '\r' => "\\r"
    case '\t' => "\\t"
    case c if c < ' ' => f"\\u${c.toInt}%04x"
    case c => c.toString
  } + "\""
}
class SourceNoCEvalIngress(id: Int, config: String) extends RawModule with NoCEvalIngressLike {
  val io = IO(new NoCEvalIngressIO)
  val request = Wire(Output(UInt(66.W)))
  request := Cat(io.flit_out.ready, io.current_cycle, io.reset.asBool)
  val response = Wire(Input(UInt(131.W)))
  // The literal host source executes the original positive-edge callback
  // before this edge. Retain its original output-register boundary here.
  val result = withClockAndReset(io.clock, false.B) { RegNext(response) }
  io.flit_out.valid := result(0); io.flit_out.head := result(1); io.flit_out.tail := result(2)
  io.flit_out.egress_id := result(66, 3); io.flit_out.unique_id := result(130, 67)
  SourceNoCEvalExports.add(NoCEvalExport("ingress", id, config, request, response, io.clock))
}
class SourceNoCEvalEgress(id: Int, config: String) extends RawModule with NoCEvalEgressLike {
  val io = IO(new NoCEvalEgressIO)
  val request = Wire(Output(UInt(196.W)))
  request := Cat(io.flit_in.unique_id, io.flit_in.ingress_id, io.flit_in.tail,
    io.flit_in.head, io.flit_in.valid, io.current_cycle, io.reset.asBool)
  val response = Wire(Input(UInt(3.W)))
  val result = withClockAndReset(io.clock, false.B) { RegNext(response) }
  io.flit_in.ready := result(0); io.success := result(1); io.fatal := result(2)
  SourceNoCEvalExports.add(NoCEvalExport("egress", id, config, request, response, io.clock))
}

/** Every original TrafficEval instance uses EvalHarness.clock. The wrapper
  * supplies exactly that original one-clock domain with a 1:1 bridge and
  * steps PeekPoke on the same clock. No original NoC or queue is replaced.
  */
class SourceNoCEvalFireSimHarness(implicit val p: Parameters) extends RawModule {
  private val evalParameters = p.alterPartial { case SourceNoCEvalEnabled => true }
  val clockBridge = Module(new RationalClockBridge(Seq(RationalClock("base", 1, 1))))
  val targetClock = clockBridge.io.clocks.head
  val resetBridge = Module(new ResetPulseBridge(ResetPulseBridgeParameters()))
  resetBridge.io.clock := targetClock
  val targetReset = resetBridge.io.reset
  midas.targetutils.GlobalResetCondition(targetReset)
  val dut = withClockAndReset(targetClock, targetReset) {
    Module(new constellation.test.EvalHarness()(evalParameters) with RequireSyncReset {
      override def desiredName = "EvalHarness"
    })
  }
  GroundTestBridge(targetClock, dut.io.success)
  val exports = SourceNoCEvalExports.take()
  require(exports.nonEmpty, "Original NoCEval endpoints must be present")
  val signals = scala.collection.mutable.ArrayBuffer[(String, Data)]()
  val metadata = exports.zipWithIndex.map { case (e, index) =>
    val name = s"noceval_${index}_${e.kind}_${e.id}"
    val request = Wire(Output(UInt(e.request.getWidth.W)))
    val response = Wire(Input(UInt(e.response.getWidth.W)))
    BoringUtils.bore(e.request, Seq(request)); BoringUtils.bore(response, Seq(e.response))
    signals += ((name + "_request", request)); signals += ((name + "_response", response))
    () => s"""{"kind":"${e.kind}","id":${e.id},"index":$index,"request":"${name}_request","request_width":${e.request.getWidth},"response":"${name}_response","response_width":${e.response.getWidth},"clock":${SourceNoCEvalExports.quote(e.clock.toAbsoluteTarget.serialize)},"config":${SourceNoCEvalExports.quote(e.config)}}"""
  }
  val unused = WireInit(false.B)
  PeekPokeBridge(targetClock, unused, signals.toSeq: _*)
  ElaborationArtefacts.add("noceval-host.json",
    s"""{"schema":1,"step_clock":"original_eval_clock_1to1","requires_source_backend":true,"requires_step_one_coordinator":true,"callback_phase":"before_target_posedge","native_response_registers":true,"endpoints":[${metadata.map(_()).mkString(",")}]}""")
}
