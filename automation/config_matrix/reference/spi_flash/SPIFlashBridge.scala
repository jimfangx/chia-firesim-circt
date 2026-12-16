package configmatrix

import chisel3._
import chisel3.util.Cat
import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem.BaseSubsystem
import freechips.rocketchip.util.ElaborationArtefacts
import sifive.blocks.devices.spi.{HasPeripherySPIFlash, PeripherySPIFlashKey, SPIFlashParams, SPIPortIO}
import chipyard.iobinders.{OverrideIOBinder, Port}
import chipyard.harness.HarnessBinder
import chipyard.iocell.GenericIOCellParams
import firechip.chip.{FireSim, FireSimGPIOBridgeEnabled}

case class SPIFlashDigitalPort(getIO: () => SPIPortIO, params: SPIFlashParams, spiId: Int)
  extends Port[SPIPortIO]

// Replace only the analog pad wrapper. The original qspi controller and all
// of its target clock/reset and register-map logic remain in DigitalTop.
class WithSPIFlashDigitalPads extends OverrideIOBinder({
  (system: HasPeripherySPIFlash) => {
    val p = system.asInstanceOf[BaseSubsystem].p
    val ports = system.qspi.zipWithIndex.map { case (s, i) =>
      val port = IO(s.cloneType).suggestName(s"spi_$i")
      port <> s
      SPIFlashDigitalPort(() => port, p(PeripherySPIFlashKey)(i), i)
    }
    (ports, Nil)
  }
})

class SPIFlashPinExchange extends Bundle {
  val request = Output(UInt(11.W))
  val response = Input(UInt(4.W))
}

// Uses the existing single PeekPoke cycle controller. The source-backed host
// must resolve request -> response before advancing each target cycle; chunk
// stepping would violate the original bidirectional-pad timing contract.
class WithSPIFlashHostBridge(readOnly: Boolean) extends Config(
  new Config((site, here, up) => {
    case FireSimGPIOBridgeEnabled => true
  }) ++
  new WithSPIFlashDigitalPads ++
  new HarnessBinder({
    case (th: FireSim, port: SPIFlashDigitalPort, chipId: Int) =>
      require(port.params.csWidth == 1, "Original SimSPIFlashModel supports one chip select")
      require(port.io.dq.size == 4, "Original SimSPIFlashModel has four DQ pads")
      val pins = Wire(new SPIFlashPinExchange)
      val drive = VecInit(port.io.dq.map(_.oe)).asUInt
      val data = VecInit(port.io.dq.map(_.o)).asUInt
      pins.request := Cat(drive, data, th.harnessBinderReset.asBool, port.io.cs(0), port.io.sck)
      port.io.dq.zipWithIndex.foreach { case (pin, j) =>
        // Original GPIO IO-cell has ie=true, so resolved pad samples reach
        // pin.i directly. Output and output-enable are sent to the host.
        pin.i := pins.response(j)
      }
      val name = s"chip_${chipId}_spiflash_${port.spiId}"
      th.registerPeekPokeSignal(name, pins)
      ElaborationArtefacts.add(s"$name.spiflash.json",
        s"""{"schema":1,"request":"${name}_request","response":"${name}_response","request_width":11,"response_width":4,"capacity_bytes":${port.params.fSize},"read_only":$readOnly,"plusarg":"spiflash${port.spiId}","request_fields":{"sck":0,"cs":1,"reset":2,"data_lsb":3,"drive_lsb":7},"requires_source_backend":true,"requires_step_one_coordinator":true}""")
  })
)

class WithReadOnlySPIFlashHostBridge extends WithSPIFlashHostBridge(true)
class WithWritableSPIFlashHostBridge extends WithSPIFlashHostBridge(false)

// Aligned original TestHarness reference, retaining the original SPI pad cells
// and original source flash model rather than the digital FireSim adapter.
class WithOriginalSPIFlashIOCells extends Config((site, here, up) => {
  case chipyard.iobinders.IOCellKey => GenericIOCellParams()
})
