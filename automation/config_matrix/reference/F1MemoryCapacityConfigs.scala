// Explicit F1 capacity compositions; keep these distinct from preservation
// coverage of the original named target configurations.
package nativecirct.validation

import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem.WithExtMemSize

class WithSixteenGiBMemory extends Config(new WithExtMemSize(16L << 30))
class WithThirtyTwoGiBMemory extends Config(new WithExtMemSize(32L << 30))
class WithFortyEightGiBMemory extends Config(new WithExtMemSize(48L << 30))
class WithSixtyFourGiBMemory extends Config(new WithExtMemSize(64L << 30))
class WithOneTwentyEightGiBMemory extends Config(new WithExtMemSize(128L << 30))
