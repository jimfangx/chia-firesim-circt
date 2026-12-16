import chisel3._
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import firesim.lib.bridgeutils._
import firesim.lib.nasti.NastiParameters
import firrtl.annotations.ReferenceTarget
import midas.core._
import midas.widgets._
import org.json4s._
import org.json4s.native.JsonMethods._

case class AllocationProbeKey(name: String, sets: Seq[AddressSet])
class AllocationProbeIO extends Bundle { val clock = Input(Clock()); val reset = Input(Bool()) }
// Exercise the real FPGATop constructor and allocator with minimal DRAM users.
// Their hardware is deliberately never elaborated: this probes allocation only.
class AllocationProbe(key: AllocationProbeKey)(implicit p: Parameters)
    extends BridgeModule[HostPortIO[AllocationProbeIO]] with UsesHostDRAM {
  def memoryRegionName = key.name
  val memorySlaveConstraints = MemorySlaveConstraints(key.sets, TransferSizes(1,64), TransferSizes(1,64))
  val memoryMasterNode = AXI4MasterNode(Seq(AXI4MasterPortParameters(
    Seq(AXI4MasterParameters(name="allocation-probe", id=IdRange(0,16))))))
  lazy val module = new BridgeModuleImp(this) {
    val io = IO(new WidgetIO)
    val hPort = IO(HostPort(new AllocationProbeIO))
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}
object GenerateHostMemoryAllocationReference extends App {
  implicit val formats: Formats = DefaultFormats
  val cases = (parse(scala.io.Source.fromFile(args(0)).mkString) \ "cases").children
  val results = cases.map { input =>
    val constructors = (input \ "constructors").children
    val annotations = constructors.zipWithIndex.map { case (c,i) =>
      val sets = (c \ "sets").children.map { pair =>
        val values = pair.extract[List[BigInt]]; AddressSet(values(0),values(1))
      }
      BridgeIOAnnotation(ReferenceTarget("Allocation", "Allocation", Nil, s"probe$i", Nil), Map.empty[String,String], clockInfo=None,
        widgetClass="AllocationProbe",widgetConstructorKey=Some(AllocationProbeKey((c \ "name").extract[String],sets)))
    }
    val bits = (input \ "host_bits").extract[Int]
    implicit val p: Parameters = Parameters.empty.alterPartial {
      case SimWrapperKey => SimWrapperConfig(annotations, Map())
      case HostMemNumChannels => 1
      case HostMemChannelKey => HostMemChannelParams(BigInt(1)<<bits,8,16)
      case CtrlNastiKey => NastiParameters(32,32,12)
      case CPUManagedAXI4Key => None
      case FPGAManagedAXI4Key => None
    }
    try {
      val top = LazyModule(new FPGATop)
      val regions = top.sortedRegionTuples.zip(top.dramOffsets).map { case ((bridges,addresses),base) =>
        val virtualBase = addresses.map(_.base).min
        val virtualBound = addresses.map(_.max).max
        val bytes = virtualBound-virtualBase+1
        JObject("name"->JString(bridges.head.memoryRegionName),"virtual_base"->JInt(virtualBase),
          "virtual_bound"->JInt(virtualBound),"requested_bytes"->JInt(bytes),
          "allocated_bytes"->JInt(((bytes+4095)>>12)<<12),"host_base"->JInt(base),
          "offset"->JInt(top.targetMemoryRegions(bridges.head.memoryRegionName)))
      }
      JObject("input"->input,"passed"->JBool(true),"total_bytes"->JInt(top.totalDRAMAllocated),"regions"->JArray(regions.toList))
    } catch { case e: IllegalArgumentException =>
      JObject("input"->input,"passed"->JBool(false),"error"->JString(e.getMessage))
    }
  }
  java.nio.file.Files.write(java.nio.file.Paths.get(args(1)),pretty(render(JArray(results))).getBytes("UTF-8"))
}
