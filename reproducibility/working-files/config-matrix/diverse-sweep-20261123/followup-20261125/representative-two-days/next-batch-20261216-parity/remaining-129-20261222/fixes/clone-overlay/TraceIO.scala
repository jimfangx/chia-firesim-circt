package testchipip.cosim

import chisel3._
import chisel3.util._
import chisel3.util.experimental.BoringUtils

import freechips.rocketchip.subsystem._
import org.chipsalliance.cde.config.{Field, Config, Parameters}
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.tilelink.{TLRAM}
import freechips.rocketchip.rocket.{TracedInstruction}
import freechips.rocketchip.util._
import freechips.rocketchip.tile.{BaseTile, TilePRCIDomain, TraceBundle}
import freechips.rocketchip.prci.{ClockSinkNode, ClockSinkParameters}
import freechips.rocketchip.diplomacy.{BundleBridgeSource, BundleBroadcast, BundleBridgeNexusNode}

//***************************************************************************
// Trace Instruction Utilities:
// used to connect the TracerV or Dromajo bridges (in FireSim and normal sim)
//***************************************************************************

case class TraceBundleWidths(retireWidth: Int, iaddr: Int, insn: Int, wdata: Option[Int], cause: Int, tval: Int, custom: Option[Int])

object TraceBundleWidths {
  def apply(t: TraceBundle): TraceBundleWidths = TraceBundleWidths(
    retireWidth = t.insns.size,
    iaddr = t.insns.head.iaddr.getWidth,
    insn = t.insns.head.insn.getWidth,
    wdata = t.insns.head.wdata.map(_.getWidth),
    cause = t.insns.head.cause.getWidth,
    tval = t.insns.head.tval.getWidth,
    custom = t.custom.map(_.getWidth))
}

// A TracedInstruction that can have its parameters serialized (insnWidths is serializable)
class SerializableTracedInstruction(widths: TraceBundleWidths) extends Bundle {
  val valid = Bool()
  val iaddr = UInt(widths.iaddr.W)
  val insn = UInt(widths.insn.W)
  val wdata = widths.wdata.map { w => UInt(w.W) }
  val priv = UInt(3.W)
  val exception = Bool()
  val interrupt = Bool()
  val cause = UInt(widths.cause.W)
  val tval = UInt(widths.tval.W)
}

class SerializableTraceBundle(val widths: TraceBundleWidths) extends Bundle {
  val insns = Vec(widths.retireWidth, new SerializableTracedInstruction(widths))
  val time = UInt(64.W)
  val custom = widths.custom.map { w => UInt(w.W) }
}


class SerializableTileTraceIO(val widths: TraceBundleWidths) extends Bundle {
  val clock = Clock()
  val reset = Bool()
  val trace = new SerializableTraceBundle(widths)
}

// A per-tile interface that includes the tile's clock and reset
class TileTraceIO(_traceType: TraceBundle) extends Bundle {
  val clock = Clock()
  val reset = Bool()
  val trace = traceType.cloneType
  def traceType = _traceType
  def numInsns = traceType.insns.size
  def traceBundleWidths = TraceBundleWidths(traceType)
  def serializableType = new SerializableTileTraceIO(traceBundleWidths)
  def asSerializableTileTrace: SerializableTileTraceIO = {
    val serializable_trace = Wire(serializableType)
    serializable_trace.clock := clock
    serializable_trace.reset := reset
    serializable_trace.trace.insns.zip(trace.insns).map{ case (l, r) =>
      l.valid := r.valid
      l.iaddr := r.iaddr
      l.insn := r.insn
      l.wdata.zip(r.wdata).map { case (l, r) => l := r }
      l.priv := r.priv
      l.exception := r.exception
      l.interrupt := r.interrupt
      l.cause := r.cause
      l.tval := r.tval
    }
    serializable_trace.trace.time := trace.time
    serializable_trace.trace.custom.zip(trace.custom).map { case (l, r) => l := r.asTypeOf(l) }
    serializable_trace
  }
}

// The IO matched on by the TracerV bridge: a wrapper around a heterogenous
// bag of vectors. Each entry is trace associated with a single tile (vector of committed instructions + clock + reset)
class TraceOutputTop(coreTraces: Seq[TraceBundle]) extends Bundle {
  val traces = Output(HeterogeneousBag.apply(coreTraces.map(t => new TileTraceIO(t))))
}

//**********************************************
// Trace IO Key/Traits:
// Used to enable/add the tport on the top level
//**********************************************

case class TracePortParams(
  print: Boolean = false
)

object TracePortKey extends Field[Option[TracePortParams]](None)

trait CanHaveTraceIO { this: HasHierarchicalElementsRootContext with InstantiatesHierarchicalElements =>
  implicit val p: Parameters

  val tileTraceNodes = traceNodes.values
  val tileTraceClockNodes: Seq[ClockSinkNode] = tile_prci_domains.values.toSeq.map { prci =>
    val node = ClockSinkNode(Seq(ClockSinkParameters()))
    node := prci.clockNode
    node
  }

  val traceIO = InModuleBody { p(TracePortKey) map ( traceParams => {
    val tileTraces = tileTraceNodes.map(_.in(0)._1).toSeq
    val tio = IO(Output(new TraceOutputTop(tileTraces)))

    // Since clock & reset are not included with the traced instruction, plumb that out manually
    def tileDomains(context: InstantiatesHierarchicalElements):
        scala.collection.immutable.SortedMap[Int, TilePRCIDomain[_]] = {
      context.tile_prci_domains ++ context.cluster_prci_domains.values.flatMap { domain =>
        tileDomains(domain.element.asInstanceOf[Cluster])
      }
    }
    val domains = tileDomains(this)
    val directClocks = tile_prci_domains.keys.zip(tileTraceClockNodes).toMap
    require(domains.keySet == traceNodes.keySet,
      "Trace ports must identify every tile's PRCI domain, including clustered tiles")
    // SortedMap.keys is a set. Zipping it directly can reorder hart/trace
    // pairs before the outer zip assigns them to the numbered trace ports.
    (tio.traces zip (traceNodes.keys.toSeq zip tileTraces)).foreach { case (port, (id, trace)) =>
      // Preserve the direct-child connection for flat systems. Clustered
      // domains need clock/reset taps through their enclosing module ports.
      if (directClocks.contains(id)) {
        port.clock := directClocks(id).in.head._1.clock
        port.reset := directClocks(id).in.head._1.reset.asBool
      } else {
        port.clock := BoringUtils.bore(domains(id).module.clock)
        port.reset := BoringUtils.bore(domains(id).module.reset).asBool
      }
      port.trace := trace
    }


    if (traceParams.print) {
      for ((trace, idx) <- tio.traces.zipWithIndex ) {
        withClockAndReset(trace.clock, trace.reset) {
          // The reverse is here to match the behavior the Cat used in the bridge
          printf(s"TRACEPORT ${idx}: %x\n", trace.trace.insns.reverse.asUInt.pad(512))
        }
      }
    }

    tio
  })}
}
