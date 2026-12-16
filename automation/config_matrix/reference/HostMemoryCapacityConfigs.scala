// Explicit capacity variants for native platform integration tests. These
// fragments change only the target's declared external-memory capacity; the
// ordinary FireSim adaptation still preserves its clocks and peripherals.
package nativecirct.validation

import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem.WithExtMemSize

class WithOneGiBMemory extends Config(new WithExtMemSize(1L << 30))
class WithTwoGiBMemory extends Config(new WithExtMemSize(2L << 30))
class WithFourGiBMemory extends Config(new WithExtMemSize(4L << 30))
class WithEightGiBMemory extends Config(new WithExtMemSize(8L << 30))
