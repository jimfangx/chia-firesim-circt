// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.Config
import chipyard.harness.WithSerialTLTiedOff

// The source binder has a Scala default argument, but no public JVM no-arg
// constructor for --configs reflection. Preserve its exact original default
// behavior in a no-argument composition suitable for the generator launcher.
class WithStandaloneLLCChipletFireSimAdapters extends Config(
  new WithSerialTLTiedOff)
