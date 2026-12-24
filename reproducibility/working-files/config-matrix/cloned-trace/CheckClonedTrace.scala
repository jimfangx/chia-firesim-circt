import org.chipsalliance.cde.config.Config
import freechips.rocketchip.subsystem._
import chipyard.config.{WithTraceIO,WithNoTraceIO}
import testchipip.cosim.TracePortKey
object CheckClonedTrace extends App {
  val fixed = args.contains("--expect-fixed")
  def normalize(tp: CanAttachTile): CanAttachTile = tp match {
    case c: CloneTileAttachParams => c.copy(cloneParams = normalize(c.cloneParams))
    case b: boom.v3.common.BoomTileAttachParams => b.copy(tileParams=b.tileParams.copy(core=b.tileParams.core.copy(trace=false)))
    case b: boom.v4.common.BoomTileAttachParams => b.copy(tileParams=b.tileParams.copy(core=b.tileParams.core.copy(trace=false)))
    case x => x
  }
  def traced(tp: CanAttachTile): Boolean = tp match {
    case c: CloneTileAttachParams => traced(c.cloneParams)
    case b: boom.v3.common.BoomTileAttachParams => b.tileParams.core.trace
    case b: boom.v4.common.BoomTileAttachParams => b.tileParams.core.trace
    case _ => true
  }
  for ((label,target) <- Seq[(String,Config)](
    "cloned-v3" -> new chipyard.Cloned64MegaBoomV3Config,
    "cloned-v4" -> new chipyard.Cloned64MegaBoomV4Config,
    "single-v3" -> new chipyard.MegaBoomV3Config,
    "single-v4" -> new chipyard.MegaBoomV4Config,
    "cloned-rocket" -> new chipyard.Cloned64RocketConfig)) {
    val base=target.toInstance
    val enabled=(new WithTraceIO ++ target)
    val disabled=(new WithNoTraceIO ++ new WithTraceIO ++ target)
    val original=base(TilesLocated(InSubsystem)); val on=enabled(TilesLocated(InSubsystem));val off=disabled(TilesLocated(InSubsystem))
    def canonical(xs: Seq[CanAttachTile]) = xs.map(normalize).map(_.toString.replaceAll("@[0-9a-fA-F]+", "@INSTANCE").replaceAll("/0x[0-9a-fA-F]+", "/CLASS"))
    require(canonical(on)==canonical(original) && canonical(off)==canonical(original),"changed non-trace tile parameters: "+label+"\n"+canonical(on).head+"\n"+canonical(original).head)
    require(enabled(TracePortKey).nonEmpty && disabled(TracePortKey).isEmpty)
    require(on.size==original.size && on.map(_.tileParams.tileId)==original.map(_.tileParams.tileId))
    if(label.startsWith("cloned-v")) {
      require(original.size==64 && original.count(_.isInstanceOf[CloneTileAttachParams])==63)
      require(on.count(traced)==(if(fixed)64 else 1),label+" unexpected enabled count")
      if(fixed)require(!off.exists(traced),label+" disabled clones retained trace")
    }else if(!label.contains("rocket"))require(on.forall(traced) && !off.exists(traced))
    println(label+" tiles="+on.size+" traced="+on.count(traced)+" non-trace parameters preserved")
  }
}
