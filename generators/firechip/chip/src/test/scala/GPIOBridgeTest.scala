package firechip.test

import chisel3._
import chisel3.util.Cat
import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem._
import sifive.blocks.devices.gpio._
import sifive.blocks.devices.pinctrl.EnhancedPinCtrl
import firechip.chip._

// A standalone boundary for differential RTL checks against the original
// GenericDigitalGPIOCell, including all eight EnhancedPinCtrl outputs.
class GPIOPinModelHarness(width: Int) extends RawModule {
  val pad = IO(Input(UInt(width.W)))
  val controls = IO(Input(UInt((8 * width).W)))
  val sampled = IO(Output(UInt(width.W)))
  val observed = IO(Output(UInt((8 * width).W)))
  val gpio = Wire(new GPIOPortIO(GPIOParams(0x10010000, width)))
  def fields(pin: EnhancedPinCtrl): Seq[Bool] =
    Seq(pin.oval, pin.oe, pin.ie, pin.pue, pin.ds, pin.ps, pin.ds1, pin.poe)
  gpio.pins.zipWithIndex.foreach { case (pin, index) =>
    fields(pin.o).zipWithIndex.foreach { case (field, bit) => field := controls(8 * index + bit) }
  }
  val model = FireSimGPIOPinModel(gpio)
  model.pad := pad
  sampled := VecInit(gpio.pins.map(_.i.ival)).asUInt
  observed := Cat(model.controls.reverse.flatMap(pin => fields(pin).reverse))
}

object GPIOBridgeTest extends App {
  if (args.head == "emit") {
    val width = args(1).toInt
    val fir = circt.stage.ChiselStage.emitCHIRRTL(new GPIOPinModelHarness(width))
    java.nio.file.Files.writeString(java.nio.file.Path.of(args(2)), fir)
  } else {
    def canonical(value: Any): String = value.toString.replaceAll("@[0-9a-fA-F]+", "@INSTANCE")
    for ((name, original) <- Seq[(String, Config)](
      "GPIO" -> new chipyard.GPIORocketConfig,
      "Rocket" -> new chipyard.RocketConfig)) {
      val base = original.toInstance
      val adapted = new WithFireSimGPIOBridge ++ original
      require(!base(FireSimGPIOBridgeEnabled) && adapted(FireSimGPIOBridgeEnabled))
      require(base(PeripheryGPIOKey) == adapted(PeripheryGPIOKey), name + " GPIO parameters changed")
      require(base(ExtMem) == adapted(ExtMem), name + " memory changed")
      require(canonical(base(TilesLocated(InSubsystem))) == canonical(adapted(TilesLocated(InSubsystem))),
        name + " tile parameters changed")
      require(canonical(base(SystemBusKey)) == canonical(adapted(SystemBusKey)), name + " sbus changed")
      require(canonical(base(PeripheryBusKey)) == canonical(adapted(PeripheryBusKey)), name + " pbus changed")
      require(canonical(base(MemoryBusKey)) == canonical(adapted(MemoryBusKey)), name + " mbus changed")
      require(canonical(base(ControlBusKey)) == canonical(adapted(ControlBusKey)), name + " cbus changed")
      require(canonical(base(FrontBusKey)) == canonical(adapted(FrontBusKey)), name + " fbus changed")
      println(name + ": complete GPIO, memory, tile and bus parameters preserved")
    }
  }
}
