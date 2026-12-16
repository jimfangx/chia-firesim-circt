package midas.core

import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import freechips.rocketchip.amba.axi4._
import firesim.lib.bridgeutils._
import firesim.lib.bridges.ClockParameters
import firrtl.annotations.{Annotation,ReferenceTarget}
import midas.widgets._
import midas.passes.fame.{FAMEChannelConnectionAnnotation,TargetClockChannel}

// Source control-width parameter oracle. Probe producers match VitisShimReference;
// VitisShim, FPGATop and vendor helper bodies remain unmodified.
// Their target is a clock-only TargetBox black box. The oracle scope is the
// Diplomacy marks a node-free reference root as inlineable. A root has no
// parent to inline into, so the harness suppresses that optimization hint only.
// The physical shim body and IP helpers remain unmodified. Scope is the
// physical shim boundary/IP collateral, not equivalence of their bridge bodies
// to the production Rocket bridges.
class VitisProbePort extends Bundle with ChannelizedHostPortIO {
  def targetClockRef: Clock = throw new IllegalStateException("no probe channels")
}
abstract class VitisProbe(implicit p: Parameters) extends BridgeModule[VitisProbePort] {
  lazy val module = new BridgeModuleImp(this) {
    val io=IO(new WidgetIO)
    val hPort=IO(new VitisProbePort)
    attach(RegInit(0.U(32.W)),"probe")
    genCRFile()
    def genHeader(base:BigInt,regions:Map[String,BigInt],sb:StringBuilder):Unit=()
  }
}
class VitisStreamProbe(implicit p:Parameters) extends VitisProbe with StreamToHostCPU {
  def toHostCPUQueueDepth=8192
  InModuleBody { streamEnq.valid:=false.B;streamEnq.bits:=0.U }
}
class VitisMemoryProbe(implicit p:Parameters) extends VitisProbe with UsesHostDRAM {
  def memoryRegionName="probe-memory"
  val memorySlaveConstraints=MemorySlaveConstraints(Seq(AddressSet(0x80000000L,4095)),TransferSizes(1,64),TransferSizes(1,64))
  val memoryMasterNode=AXI4MasterNode(Seq(AXI4MasterPortParameters(Seq(AXI4MasterParameters(name="reference-memory",id=IdRange(0,16))))))
  InModuleBody {
    val (mem,_)=memoryMasterNode.out.head
    mem.aw.valid:=false.B;mem.aw.bits:=DontCare
    mem.w.valid:=false.B;mem.w.bits:=DontCare
    mem.ar.valid:=false.B;mem.ar.bits:=DontCare
    mem.b.ready:=false.B;mem.r.ready:=false.B
  }
}
object GenerateVitisControlWidthReference extends App {
  require(args.length==4,"directory, memory, stream, control-address-bits")
  val directory=java.nio.file.Paths.get(args(0));java.nio.file.Files.createDirectories(directory)
  val memory=args(1).toBoolean;val stream=args(2).toBoolean
  val clock=RationalClock("reference",1,1)
  val target=ReferenceTarget("ReferenceTarget","ReferenceTarget",Nil,"clock_bits",Nil)
  val clockChannel=FAMEChannelConnectionAnnotation("clock",TargetClockChannel(Seq(clock),Seq(1)),None,None,Some(Seq(target)))
  val bridgeClock=BridgeIOAnnotation(ReferenceTarget("ReferenceTarget","ReferenceTarget",Nil,"clockBridge",Nil),Map.empty[String,String],None,"midas.widgets.ClockBridgeModule",Some(ClockParameters(Seq(clock))))
  def bridge(cls:String)=BridgeIOAnnotation(ReferenceTarget("ReferenceTarget","ReferenceTarget",Nil,cls,Nil),Map.empty[String,String],Some(clock),"midas.core."+cls,None)
  val annotations:Seq[Annotation]=Seq(clockChannel,bridgeClock)++(if(memory)Seq(bridge("VitisMemoryProbe"))else Seq())++(if(stream)Seq(bridge("VitisStreamProbe"))else Seq())
  val toCPU=new StreamAllocator;val fromCPU=new StreamAllocator;val toPeer=new StreamAllocator
  implicit val p:Parameters=(new midas.VitisConfig).toInstance.alterPartial {
    case CtrlNastiKey=>firesim.lib.nasti.NastiParameters(32,args(3).toInt,1)
    case SimWrapperKey=>SimWrapperConfig(annotations,Map())
    case ToCPUStreamAllocatorKey=>toCPU
    case FromCPUStreamAllocatorKey=>fromCPU
    case ToPeerFPGAStreamAllocatorKey=>toPeer
  }
  var outer:midas.platform.VitisShim=null
  val generator=()=>{chisel3.experimental.annotate(new chisel3.experimental.ChiselAnnotation {def toFirrtl=midas.stage.OutputBaseFilenameAnnotation("source")});outer=LazyModule(new midas.platform.VitisShim { override lazy val desiredName="VitisShim"; override def shouldBeInlined=false });outer.module}
  val stage=new ChiselStage
  if(sys.env.get("VITIS_REFERENCE_CHIRRTL").contains("1")) stage.emitChirrtl(generator(),Array("--target-dir",args(0)))
  else stage.emitVerilog(generator(),Array("--target-dir",args(0)))
  val header=new StringBuilder;outer.genHeader(header,"ReferenceTarget")
  java.nio.file.Files.write(directory.resolve("source.const.h"),header.toString.getBytes("UTF-8"))
  val verilog=new StringBuilder;outer.genVHeader(verilog)
  java.nio.file.Files.write(directory.resolve("source.const.vh"),verilog.toString.getBytes("UTF-8"))
  println(s"SHIM_MEMORY=$memory SHIM_STREAM=$stream")
}
