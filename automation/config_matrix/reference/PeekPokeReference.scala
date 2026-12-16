import chisel3._
import chisel3.stage.ChiselStage
import chisel3.util.experimental.BoringUtils
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.lib.bridges.{PeekPokeKey, PeekPokeTokenizedIO}
import firesim.lib.bridgeutils.SerializationUtils._
import firesim.lib.nasti.NastiParameters
import midas.core._
import midas.widgets._
import org.json4s._
import org.json4s.native.JsonMethods._

// Elaborate the complete original widget, including its actual per-channel
// counters, chunk registers, STEP queue, MCR transport and driver constructor.
class PeekPokeReference(key: PeekPokeKey, observe: Boolean = false)(implicit p: Parameters)
    extends LazyModule with HasWidgets {
  val bridge = addWidget(new PeekPokeBridgeModule(key))
  lazy val module = new LazyModuleImp(this) {
    val ctrl = IO(Flipped(WidgetMMIO()))
    genCtrlIO(ctrl)
    val hPort = IO(PeekPokeTokenizedIO(key))
    hPort <> bridge.module.hPort
    if (observe) {
      // Only observation wires are inserted; widget state and update logic
      // remain the original source. This lets the native engine consume the
      // real STEP dequeue, poke snoops and chunk values from its source bank.
      def observeSignal[T <: Data](name: String, signal: T): T = {
        val output = IO(Output(chiselTypeOf(signal))).suggestName(name)
        output := DontCare
        BoringUtils.bore(signal, Seq(output))
        output
      }
      // Anonymous implementation members are private in Scala's public
      // refinement. Read their existing Data objects without rewriting the
      // widget source or changing any register/update expression.
      def internal[T](name: String): T = {
        val field = bridge.module.getClass.getDeclaredField(name)
        field.setAccessible(true)
        field.get(bridge.module).asInstanceOf[T]
      }
      val step = internal[chisel3.util.DecoupledIO[UInt]]("step")
      observeSignal("observe_step_valid", step.valid)
      observeSignal("observe_step_bits", step.bits)
      observeSignal("observe_tCycle", internal[UInt]("tCycle"))
      val done = observeSignal("observe_done", internal[Bool]("done"))
      val pokes = internal[scala.collection.mutable.ArrayBuffer[(Seq[Int], Bool)]]("channelPokes")
      pokes.zipWithIndex.foreach { case ((_, poke), index) =>
        observeSignal(s"observe_poke_$index", poke)
      }
      val flags = internal[scala.collection.mutable.ArrayBuffer[Bool]]("outputPrecisePeekableFlags")
      val preciseFlags = flags.zipWithIndex.map { case (flag, index) =>
        observeSignal(s"observe_precise_$index", flag)
      }
      val precise = IO(Output(Bool())).suggestName("observe_precise")
      precise := (done +: preciseFlags.toSeq).reduce(_ && _)
    }
  }
}

object GeneratePeekPokeReference extends App {
  require(args.length == 2 || args.length == 3, "constructor-key.json, output-directory, optional --observe")
  require(args.length == 2 || args(2) == "--observe")
  implicit val formats: Formats = DefaultFormats
  val input = parse(scala.io.Source.fromFile(args(0)).mkString)
  def fields(name: String): Seq[SerializableField] = (input \ name).children.map { field =>
    SerializableField((field \ "name").extract[String],
      SerializableType((field \ "tpe" \ "typeString").extract[String]),
      (field \ "fieldWidth").extract[Int])
  }
  val key = PeekPokeKey(fields("peeks"), fields("pokes"), (input \ "maxChannelDecoupling").extract[Int])
  implicit val p: Parameters = Parameters.empty.alterPartial {
    case CtrlNastiKey => NastiParameters(32, 25, 12)
  }
  val outer = LazyModule(new PeekPokeReference(key, args.length == 3))
  (new ChiselStage).emitVerilog(outer.module, Array("--target-dir", args(1)))
  val directory = java.nio.file.Paths.get(args(1))
  val header = new StringBuilder
  outer.genWidgetHeaders(header, Map.empty[String, BigInt])
  java.nio.file.Files.writeString(directory.resolve("source.const.h"), header.toString)
  val expectedWords = 6 + (key.pokes ++ key.peeks).map(f => (f.fieldWidth + 31) / 32).sum
  require(outer.bridge.module.numRegs == expectedWords, "Unexpected source register allocation")
  println(s"SOURCE_WORDS=${outer.bridge.module.numRegs} POKES=${key.pokes.size} PEEKS=${key.peeks.size}")
}
