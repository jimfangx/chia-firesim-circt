package midas
import org.chipsalliance.cde.config.Config
import midas.core._

class CorigineMimicTurboGTConfig
    extends Config(new Config((_, _, _) => {
      case HostMemChannelKey  =>
        HostMemChannelParams(
          size      = 0x200000000L, // 8 GiB — MimicTurbo GT has 4× 16 Gb x16 DDR4 components
          beatBytes = 8,
          idBits    = 16,
        )
      case F1ShimHasQSFPPorts => true
    }) ++ new XilinxAlveoU250Config)

