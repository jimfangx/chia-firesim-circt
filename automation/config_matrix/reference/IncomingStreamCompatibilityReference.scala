package midas.core

import chisel3._
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.lib.bridgeutils._
import firrtl.annotations.ReferenceTarget
import midas.widgets._
import firechip.goldengateimplementations.{LoopbackNIC, SimpleNICBridgeModule}
import org.json4s._
import org.json4s.native.JsonMethods._

// Exercise the original FPGATop constructor and real SimpleNIC stream mixins.
// This stops before module elaboration; it proves constructor compatibility,
// never RTL correctness or support for other bridge classes.
object GenerateIncomingStreamCompatibilityReference extends App {
  require(args.length == 1 || args.length == 4, "output JSON, optional platform/count/loopback")
  val platforms = if (args.length == 4) Seq(args(1)) else Seq("vitis", "f2", "u250")
  val counts = if (args.length == 4) Seq(args(2).toInt) else Seq(0, 1, 2)
  val modes = if (args.length == 4) Seq(args(3).toBoolean) else Seq(false, true)
  val rows = for {
    platform <- platforms
    count <- counts
    loopback <- modes
  } yield {
    val base: Parameters = platform match {
      case "vitis" => new midas.VitisConfig().toInstance
      case "f2" => new midas.F2Config().toInstance
      case "u250" => new midas.XilinxAlveoU250Config().toInstance
    }
    val annotations = (0 until count).map { i =>
      BridgeIOAnnotation(ReferenceTarget("Compatibility", "Compatibility", Nil, s"nic$i", Nil),
        Map.empty[String,String], None, classOf[SimpleNICBridgeModule].getName, None)
    }
    implicit val p: Parameters = base.alterPartial {
      case SimWrapperKey => SimWrapperConfig(annotations, Map())
      case ToCPUStreamAllocatorKey => new StreamAllocator
      case FromCPUStreamAllocatorKey => new StreamAllocator
      case ToPeerFPGAStreamAllocatorKey => new StreamAllocator
      case LoopbackNIC => loopback
    }
    val result = try {
      val top = LazyModule(new FPGATop)
      val engine = top.streamingEngine.map(_.getClass.getName)
      JObject("accepted"->JBool(true), "engine"->engine.map(JString(_)).getOrElse(JNull),
        "sources"->JInt(top.toCPUStreamParams.size), "sinks"->JInt(top.fromCPUStreamParams.size),
        "cpu_interface_present"->JBool(top.cpuManagedAXI4NodeTuple.nonEmpty),
        "fpga_interface_present"->JBool(top.fpgaManagedAXI4NodeTuple.nonEmpty))
    } catch {
      case error: IllegalArgumentException =>
        require(platform == "vitis" && count > 0 &&
          error.getMessage.contains("FPGAManagedStreamEngine does not currently support FPGA-sunk streams."),
          s"Unexpected original constructor failure: $platform/$count/$loopback: $error")
        JObject("accepted"->JBool(false), "exception_class"->JString(error.getClass.getName),
          "reason"->JString(error.getMessage))
    }
    JObject("platform"->JString(platform), "nic_count"->JInt(count), "compile_time_loopback"->JBool(loopback),
      "result"->result)
  }
  val expectedRejections = platforms.count(_ == "vitis") * counts.count(_ > 0) * modes.size
  require(rows.count(r => (r \ "result" \ "accepted") == JBool(false)) == expectedRejections)
  java.nio.file.Files.writeString(java.nio.file.Paths.get(args(0)), pretty(render(JArray(rows.toList))))
}
