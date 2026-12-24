object CospikePlatformMemoryParameters extends App {
 import midas.core._
 for ((name,p) <- Seq("nitefury" -> new firesim.configs.BaseNitefuryConfig,
                     "vcu118" -> new firesim.configs.BaseXilinxVCU118Config,
                     "f2" -> new firesim.configs.BaseF2Config)) {
  val bytes=p(HostMemChannelKey).size;val channels=p(HostMemNumChannels)
  println(s"PLATFORM_MEMORY $name $bytes $channels ${bytes*channels}")
 }
}
