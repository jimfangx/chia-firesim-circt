// See LICENSE for license details.

// FireSim instrumentation must refer to the hardware of a diplomatic clone's
// prototype. Accessing clone.module attempts to construct a second Chisel module
// outside Module(...); the clone already instantiates the prototype's hardware.
package org.chipsalliance.diplomacy.lazymodule {
  object FireSimClonePrototypes {
    def apply(module: LazyModule): LazyModule =
      module.cloneProto.map(apply).getOrElse(module)
  }
}
