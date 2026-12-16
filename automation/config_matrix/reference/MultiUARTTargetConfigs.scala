package chipyard
import org.chipsalliance.cde.config.Config

// Supplemental target variants. WithUART appends peripherals, retaining the
// parent Config's memory map, clocks, existing UART and other peripherals.
class MultiUART2RocketConfig extends Config(
  new chipyard.config.WithUART(baudrate = 57600, address = 0x10021000) ++ new RocketConfig)
class MultiUART4RocketConfig extends Config(
  new chipyard.config.WithUART(baudrate = 230400, address = 0x10023000) ++
  new chipyard.config.WithUART(baudrate = 38400, address = 0x10022000) ++
  new chipyard.config.WithUART(baudrate = 57600, address = 0x10021000) ++ new RocketConfig)
