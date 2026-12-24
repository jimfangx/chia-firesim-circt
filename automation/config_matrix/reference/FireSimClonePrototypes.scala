package configmatrix {
  import org.chipsalliance.cde.config.Config
  import firechip.chip.{FireSimMultiCycleRegFile, FireSimFAME5}

  // Reference-only: the original harness can elaborate cloned tiles when the
  // two annotation producers are disabled. These keys do not change target RTL.
  class WithoutFireSimTileAnnotations extends Config((site, here, up) => {
    case FireSimMultiCycleRegFile => false
    case FireSimFAME5 => false
  })

  // Exercise the original collection expression without any hardware mutation.
  // Data identity affects the hash order of Set[(Int, Data)], so the outer zip
  // cannot use the result of SortedMap.keys.zip directly.
  object FireSimTraceOrderCheck extends App {
    var unordered = 0
    for (count <- 1 to 128) {
      val keys = scala.collection.immutable.SortedMap(
        (0 until count).map(i => i -> new Object): _*).keys
      val traces = (0 until count).map(_ => new Object)
      val old = (keys zip traces).toSeq.map(_._1)
      val ordered = (keys.toSeq zip traces).map(_._1)
      require(ordered == (0 until count), s"Trace order changed for $count harts")
      if (old != ordered) unordered += 1
    }
    require(unordered > 0, "Original set zip must reproduce the ordering defect")
    println(s"Trace order:128 ordered cases passed; original set zip scrambled $unordered cases")
  }
}
