import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti._
import midas.models._
import midas.widgets._

class FASEDMMIOReferenceIO(np: NastiParameters,limit: Int)(implicit p: Parameters) extends WidgetIO {
 val requests=Flipped(new NastiReqChannels(np))
 val targetRead=Decoupled(new NastiReadDataChannel(np))
 val targetWrite=Decoupled(new NastiWriteResponseChannel(np))
 val egressReq=new EgressReq(np)
 val egressResp=Flipped(new EgressResp(np))
 val fire=Input(Bool());val modelReset=Input(Bool())
 val cycle=Output(UInt(64.W))
 val pendingReads=Output(new Bundle{val value=UInt(log2Ceil(limit+1).W);val full=Bool()})
 val pendingWrites=Output(new Bundle{val awValue=UInt(log2Ceil(limit+1).W);val wValue=UInt(log2Ceil(limit+1).W);val awFull=Bool();val wFull=Bool()})
 val hostRValid=Input(Bool());val hostRReady=Input(Bool());val hostBValid=Input(Bool());val hostBReady=Input(Bool())
 val hostRResp=Input(UInt(2.W));val hostBResp=Input(UInt(2.W));val relaxed=Output(Bool())
}
// Original Widget.attachIO/register generation/MCRFile, and complete original
// LatencyPipe computation. Only functional host responses and targetFire are cuts.
class FASEDMMIOReferenceWidget(np: NastiParameters,base: Int)(implicit p: Parameters) extends Widget {
 lazy val module=new WidgetImp(this) {
  val original=p(MemModelKey).asInstanceOf[LatencyPipeConfig]
  val cfg=original.copy(params=original.params.copy(xactionCounters=true,beatCounters=true,occupancyHistograms=Seq(0,2,4,8)))
  val io=IO(new FASEDMMIOReferenceIO(np,cfg.maxReads))
  val model=withClockAndReset((clock.asUInt & io.fire.asUInt).asBool.asClock,io.modelReset){Module(new ObservedLatencyPipe(cfg))}
  model.io.tNasti.aw<>io.requests.aw;model.io.tNasti.w<>io.requests.w;model.io.tNasti.ar<>io.requests.ar
  io.targetRead<>model.io.tNasti.r;io.targetWrite<>model.io.tNasti.b
  io.egressReq<>model.io.egressReq;model.io.egressResp<>io.egressResp
  io.cycle:=model.observedCycle;io.pendingReads:=model.observedReads;io.pendingWrites:=model.observedWrites
  val funcModelRegs=Wire(new FuncModelProgrammableRegs)
  io.relaxed:=funcModelRegs.relaxFunctionalModel
  // FASEDMemoryTimingModel.scala retains the executable B-error capture of R.resp.
  val rrespError=RegEnable(io.hostRResp,0.U,io.hostRResp=/=0.U&&io.hostRValid&&io.hostRReady)
  val brespError=RegEnable(io.hostRResp,0.U,io.hostBResp=/=0.U&&io.hostBValid&&io.hostBReady)
  attachIO(model.io.mmReg)
  attachIO(funcModelRegs)
  attach(rrespError,"rrespError",ReadOnly,substruct=false)
  attach(brespError,"brespError",ReadOnly,substruct=false)
  require(numRegs==21)
  genCRFile()
  def genHeader(base: BigInt,memoryRegions: Map[String,BigInt],sb: StringBuilder): Unit=()
 }
}
class MultiFASEDMMIOReference(count: Int,base: Int) extends Module {
 for(i<-0 until count) {
  val np=NastiParameters(if(i%2==0)64 else 128,32+i%5,if(i%2==0)4 else 7)
  val config=if(base==32)new LBP32R32W else new WithDefaultMemModel
  implicit val p: Parameters=config.toInstance.alterPartial {
   case CtrlNastiKey=>NastiParameters(32,if(base==32)32 else 25,12)
   case junctions.NastiKey=>np
   case FasedAXI4Edge=>Some(AXI4EdgeSummary(Seq(1,8,3,16,8,1,4,2)(i%8),Seq(1,3,8,17,4,2,16,5)(i%8),Some(Seq(1,2,8,1,8,256,2,4)(i%8)),Some(Seq(1,1,10,17,33,2,8,16)(i%8)),Seq(AddressSet(BigInt(1)<<31,(BigInt(1)<<28)-1))))
  }
  val child=Module(LazyModule(new FASEDMMIOReferenceWidget(np,base)).module)
  val ctrl=IO(Flipped(new NastiIO(p(CtrlNastiKey)))).suggestName(s"ctrl_$i");child.io.ctrl<>ctrl
  val req=IO(chiselTypeOf(child.io.requests)).suggestName(s"requests_$i");child.io.requests<>req
  val tr=IO(chiselTypeOf(child.io.targetRead)).suggestName(s"targetRead_$i");tr<>child.io.targetRead
  val tw=IO(chiselTypeOf(child.io.targetWrite)).suggestName(s"targetWrite_$i");tw<>child.io.targetWrite
  val erq=IO(chiselTypeOf(child.io.egressReq)).suggestName(s"egressReq_$i");erq<>child.io.egressReq
  val ers=IO(chiselTypeOf(child.io.egressResp)).suggestName(s"egressResp_$i");child.io.egressResp<>ers
  val fire=IO(Input(Bool())).suggestName(s"fire_$i");child.io.fire:=fire
  val mr=IO(Input(Bool())).suggestName(s"modelReset_$i");child.io.modelReset:=mr
  val cyc=IO(chiselTypeOf(child.io.cycle)).suggestName(s"cycle_$i");cyc:=child.io.cycle
  val pr=IO(chiselTypeOf(child.io.pendingReads)).suggestName(s"pendingReads_$i");pr:=child.io.pendingReads
  val pw=IO(chiselTypeOf(child.io.pendingWrites)).suggestName(s"pendingWrites_$i");pw:=child.io.pendingWrites
  val rvalid=IO(Input(Bool())).suggestName(s"hostRValid_$i");child.io.hostRValid:=rvalid
  val rready=IO(Input(Bool())).suggestName(s"hostRReady_$i");child.io.hostRReady:=rready
  val bvalid=IO(Input(Bool())).suggestName(s"hostBValid_$i");child.io.hostBValid:=bvalid
  val bready=IO(Input(Bool())).suggestName(s"hostBReady_$i");child.io.hostBReady:=bready
  val rresp=IO(Input(UInt(2.W))).suggestName(s"hostRResp_$i");child.io.hostRResp:=rresp
  val bresp=IO(Input(UInt(2.W))).suggestName(s"hostBResp_$i");child.io.hostBResp:=bresp
  val relaxed=IO(Output(Bool())).suggestName(s"relaxed_$i");relaxed:=child.io.relaxed
 }
}
object GenerateMultiFASEDMMIOReference extends App {
 (new ChiselStage).emitVerilog(new MultiFASEDMMIOReference(args(1).toInt,args(2).toInt),Array("--target-dir",args(0)))
}
