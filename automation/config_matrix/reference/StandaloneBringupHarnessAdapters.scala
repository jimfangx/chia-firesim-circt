package configmatrix

import chisel3._
import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem.ExtMem
import chipyard.harness.{HarnessBinder, WithSerialTLTiedOff}
import chipyard.iobinders.UARTTSIPort
import firechip.chip.{FireSim, MainMemoryConsts}
import firechip.bridgestubs.TSIBridge
import testchipip.serdes.SerialWidthAdapter
import testchipip.tsi.{TSI, TSIIO}
import testchipip.uart.UARTToSerial

// Preserve ChipBringupHostConfig's original standalone harness: the external
// serial-TL link is tied off, while the UART-TSI device is exercised through its
// real UARTToSerial and 8-to-32-bit adapter. Only SimTSI is replaced by TSIBridge.
// This composition is for the standalone host, not a tethered two-chip design.
class WithFireSimBringupUARTTSI extends HarnessBinder({
  case (th: FireSim, port: UARTTSIPort, chipId: Int) => {
    withClockAndReset(th.harnessBinderClock, th.harnessBinderReset) {
      val freq = th.getHarnessBinderClockFreqHz.toInt
      val uart_to_serial = Module(new UARTToSerial(freq, port.io.uart.c))
      val serial_width_adapter = Module(new SerialWidthAdapter(8, TSI.WIDTH))
      val hasMainMemory = th.chipParameters(chipId)(ExtMem).isDefined
      val mainMemoryName = Option.when(hasMainMemory)(MainMemoryConsts.globalName(chipId))
      TSIBridge(th.harnessBinderClock, TSIIO(serial_width_adapter.io.wide),
        mainMemoryName, th.harnessBinderReset.asBool)(th.p)
      assert(!uart_to_serial.io.dropped)
      serial_width_adapter.io.narrow.flipConnect(uart_to_serial.io.serial)
      uart_to_serial.io.uart.rxd := port.io.uart.txd
      port.io.uart.rxd := uart_to_serial.io.uart.txd
    }
  }
})

class WithStandaloneBringupFireSimAdapters extends Config(
  new WithFireSimBringupUARTTSI ++ new WithSerialTLTiedOff)
