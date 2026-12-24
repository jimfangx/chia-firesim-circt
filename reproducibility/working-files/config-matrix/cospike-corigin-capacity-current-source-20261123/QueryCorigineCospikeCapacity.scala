object QueryCorigineCospikeCapacity extends App {
 import midas.core._
 val p=new firesim.configs.BaseCorigineMimicTurboGTConfig
 val bytes=p(HostMemChannelKey).size;val channels=p(HostMemNumChannels)
 println(s"CORIGINE_CAPACITY $bytes $channels ${bytes*channels}")
}
