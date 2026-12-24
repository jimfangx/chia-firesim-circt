package firesim.configs
import org.chipsalliance.cde.config.Config

class BaseXilinxAlveoV80Config
    extends Config(
      new WithDefaultMemModel ++
        new WithWiringTransform ++
        new WithAsyncResetReplacement ++
        new midas.XilinxAlveoV80Config
    )

