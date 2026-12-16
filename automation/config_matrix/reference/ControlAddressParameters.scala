import org.chipsalliance.cde.config.Config
import midas.widgets.CtrlNastiKey

// Evaluate the actual compiler Configs. Preserve data and ID widths when
// overriding the source CtrlNastiKey address width; instantiate no target RTL.
object ControlAddressParameters extends App {
  require(args.nonEmpty)
  for (name <- args) {
    val base = Class.forName(name).getDeclaredConstructor().newInstance()
      .asInstanceOf[Config].toInstance
    val original = base(CtrlNastiKey)
    for (bits <- Seq(13, 16, 32)) {
      val p = base.alterPartial {
        case CtrlNastiKey => original.copy(addrBits = bits)
      }
      val actual = p(CtrlNastiKey)
      require(actual.dataBits == original.dataBits && actual.idBits == original.idBits)
      require(actual.addrBits == bits)
      println(s"""{"platform":"$name","defaultAddressBits":${original.addrBits},"addressBits":${actual.addrBits},"dataBits":${actual.dataBits},"idBits":${actual.idBits}}""")
    }
  }
}
