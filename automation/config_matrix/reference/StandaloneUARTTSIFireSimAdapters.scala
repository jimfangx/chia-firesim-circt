// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.Config
import chipyard.harness.{HarnessBinder, WithSerialTLTiedOff}
import chipyard.iobinders.UARTTSIPort
import firechip.chip.FireSim
import firechip.bridgestubs.UARTBridge

/** UARTTSIRocketConfig's original harness uses UARTAdapter and a raw UART
  * endpoint, rather than SimTSI/UARTToSerial. Preserve that endpoint and its
  * harness sampling clock when replacing only the simulator UART adapter.
  */
class WithFireSimRawUARTForUARTTSI extends HarnessBinder({
  case (th: FireSim, port: UARTTSIPort, chipId: Int) => {
    val harnessFrequencyMHz = th.getHarnessBinderClockFreqMHz.toInt
    require(harnessFrequencyMHz > 0,
      "UARTTSI raw UART bridge requires the original positive harness frequency")
    UARTBridge(th.harnessBinderClock, port.io.uart,
      th.harnessBinderReset.asBool, harnessFrequencyMHz)(th.p)
  }
})

// The source standalone target deliberately ties off its separate SerialTL
// link. Give that original binder priority over the default FireSim TSI binder.
class WithStandaloneUARTTSIFireSimAdapters extends Config(
  new WithFireSimRawUARTForUARTTSI ++ new WithSerialTLTiedOff)
