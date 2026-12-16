import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti._
import midas.models._

// Observation ports expose existing state without changing its computation.
class ObservedLatencyPipe(cfg: LatencyPipeConfig)(implicit p: Parameters) extends LatencyPipe(cfg) {
 val observedCycle=IO(Output(UInt(64.W)));observedCycle:=tCycle
 val observedReads=IO(Output(new Bundle{val value=UInt(chisel3.util.log2Ceil(cfg.maxReads+1).W);val full=Bool()}))
 observedReads.value:=pendingReads.value;observedReads.full:=pendingReads.full
 val observedWrites=IO(Output(new Bundle{val awValue=UInt(chisel3.util.log2Ceil(cfg.maxWrites+1).W);val wValue=UInt(chisel3.util.log2Ceil(cfg.maxWrites+1).W);val awFull=Bool();val wFull=Bool()}))
 observedWrites.awValue:=pendingAWReq.value;observedWrites.wValue:=pendingWReq.value
 observedWrites.awFull:=pendingAWReq.full;observedWrites.wFull:=pendingWReq.full
}
// Complete original LatencyPipe/TimingModel, with explicit request and egress
// boundaries. Each model uses the source targetFire-qualified model clock.
class FASEDTimingReference(index: Int,base: Int) extends Module {
  val np=NastiParameters(if(index%2==0)64 else 128,32+index%5,if(index%2==0)4 else 7)
  val flight=Seq(1,1,10,17,33,2,8,16)(index%8)
  val limit=math.min(base,flight)
  val config=if(base==32)new LBP32R32W else new WithDefaultMemModel
  implicit val p: Parameters=config.toInstance.alterPartial {
    case junctions.NastiKey => np
    case FasedAXI4Edge => Some(AXI4EdgeSummary(Seq(1,8,3,16,8,1,4,2)(index%8),
      Seq(1,3,8,17,4,2,16,5)(index%8),Some(Seq(1,2,8,1,8,256,2,4)(index%8)),Some(flight),
      Seq(AddressSet(BigInt(1)<<31,(BigInt(1)<<28)-1))))
  }
  val cfg=p(MemModelKey).asInstanceOf[LatencyPipeConfig]
  require(cfg.maxReads==limit&&cfg.maxWrites==limit && !cfg.useLLCModel)
  val fire=IO(Input(Bool()));val modelReset=IO(Input(Bool()))
  val model=withClockAndReset((clock.asUInt & fire.asUInt).asBool.asClock,modelReset){Module(new ObservedLatencyPipe(cfg))}
  val requests=IO(Flipped(new NastiReqChannels(np)))
  model.io.tNasti.aw<>requests.aw;model.io.tNasti.w<>requests.w;model.io.tNasti.ar<>requests.ar
  val targetRead=IO(chisel3.util.Decoupled(new NastiReadDataChannel(np)));targetRead<>model.io.tNasti.r
  val targetWrite=IO(chisel3.util.Decoupled(new NastiWriteResponseChannel(np)));targetWrite<>model.io.tNasti.b
  val egressReq=IO(chiselTypeOf(model.io.egressReq));egressReq<>model.io.egressReq
  val egressResp=IO(chiselTypeOf(model.io.egressResp));model.io.egressResp<>egressResp
  val readMax=IO(Input(UInt(chisel3.util.log2Ceil(limit+1).W)));model.io.mmReg.readMaxReqs:=readMax
  val writeMax=IO(Input(UInt(chisel3.util.log2Ceil(limit+1).W)));model.io.mmReg.writeMaxReqs:=writeMax
  val readLatency=IO(Input(UInt(32.W)));model.io.mmReg.readLatency:=readLatency
  val writeLatency=IO(Input(UInt(32.W)));model.io.mmReg.writeLatency:=writeLatency
  val cycle=IO(chiselTypeOf(model.observedCycle));cycle:=model.observedCycle
  val pendingReads=IO(chiselTypeOf(model.observedReads));pendingReads:=model.observedReads
  val pendingWrites=IO(chiselTypeOf(model.observedWrites));pendingWrites:=model.observedWrites
}
class MultiFASEDTimingReference(count: Int,base: Int) extends Module {
 for(i<-0 until count){val child=Module(new FASEDTimingReference(i,base))
  val fire=IO(Input(Bool())).suggestName(s"fire_$i");child.fire:=fire
  val mr=IO(Input(Bool())).suggestName(s"modelReset_$i");child.modelReset:=mr
  val req=IO(chiselTypeOf(child.requests)).suggestName(s"requests_$i");child.requests<>req
  val tr=IO(chiselTypeOf(child.targetRead)).suggestName(s"targetRead_$i");tr<>child.targetRead
  val tw=IO(chiselTypeOf(child.targetWrite)).suggestName(s"targetWrite_$i");tw<>child.targetWrite
  val erq=IO(chiselTypeOf(child.egressReq)).suggestName(s"egressReq_$i");erq<>child.egressReq
  val ers=IO(chiselTypeOf(child.egressResp)).suggestName(s"egressResp_$i");child.egressResp<>ers
  val rm=IO(chiselTypeOf(child.readMax)).suggestName(s"readMax_$i");child.readMax:=rm
  val wm=IO(chiselTypeOf(child.writeMax)).suggestName(s"writeMax_$i");child.writeMax:=wm
  val rl=IO(chiselTypeOf(child.readLatency)).suggestName(s"readLatency_$i");child.readLatency:=rl
  val wl=IO(chiselTypeOf(child.writeLatency)).suggestName(s"writeLatency_$i");child.writeLatency:=wl
  val tc=IO(chiselTypeOf(child.cycle)).suggestName(s"cycle_$i");tc:=child.cycle
  val pr=IO(chiselTypeOf(child.pendingReads)).suggestName(s"pendingReads_$i");pr:=child.pendingReads
  val pw=IO(chiselTypeOf(child.pendingWrites)).suggestName(s"pendingWrites_$i");pw:=child.pendingWrites
 }
}
object GenerateMultiFASEDTimingReference extends App {
 (new ChiselStage).emitVerilog(new MultiFASEDTimingReference(args(1).toInt,args(2).toInt),Array("--target-dir",args(0)))
}
