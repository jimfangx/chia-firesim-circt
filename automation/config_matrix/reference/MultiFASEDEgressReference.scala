import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import firesim.lib.nasti._
import midas.models._

// Original ReadEgress, WriteEgress and AXI4Releaser. Only host/token/timing
// boundaries and the targetFire-qualified model clock are adapted here.
class FASEDEgressReference(index: Int, base: Int) extends Module {
  val params=NastiParameters(if(index%2==0)64 else 128,32+index%5,if(index%2==0)4 else 7)
  val limit=math.min(base,Seq(1,1,10,17,33,2,8,16)(index%8))
  val beats=Seq(1,8,3,16,8,1,4,2)(index%8)
  val reuse=Seq(1,2,8,1,8,256,2,4)(index%8)
  val fire=IO(Input(Bool()))
  val egressReset=IO(Input(Bool()))
  val modelReset=IO(Input(Bool()))
  val read=Module(new ReadEgress(params,limit,beats,reuse))
  val write=Module(new WriteEgress(params,limit,beats,reuse))
  read.reset:=egressReset;write.reset:=egressReset
  // Same gated edge as the source model; input fire is stable while clock is low.
  val release=withClockAndReset((clock.asUInt & fire.asUInt).asBool.asClock,modelReset) { Module(new AXI4Releaser(params)) }
  val hostRead=IO(chiselTypeOf(read.io.enq));read.io.enq<>hostRead
  val hostWrite=IO(chiselTypeOf(write.io.enq));write.io.enq<>hostWrite
  val nextRead=IO(chiselTypeOf(release.io.nextRead));release.io.nextRead<>nextRead
  val nextWrite=IO(chiselTypeOf(release.io.nextWrite));release.io.nextWrite<>nextWrite
  val targetRead=IO(chiselTypeOf(release.io.r));targetRead<>release.io.r
  val targetWrite=IO(chiselTypeOf(release.io.b));targetWrite<>release.io.b
  read.io.req.t:=release.io.egressReq.r;read.io.req.hValid:=fire
  write.io.req.t:=release.io.egressReq.b;write.io.req.hValid:=fire
  release.io.egressResp.rBits:=read.io.resp.tBits;read.io.resp.tReady:=release.io.egressResp.rReady
  release.io.egressResp.bBits:=write.io.resp.tBits;write.io.resp.tReady:=release.io.egressResp.bReady
  val readReady=IO(Output(Bool()));readReady:=read.io.resp.hValid
  val writeReady=IO(Output(Bool()));writeReady:=write.io.resp.hValid
}
class MultiFASEDEgressReference(count: Int,base: Int) extends Module {
  for(i <- 0 until count) {
    val child=Module(new FASEDEgressReference(i,base))
    val fire=IO(Input(Bool())).suggestName(s"fire_$i");child.fire:=fire
    val er=IO(Input(Bool())).suggestName(s"egressReset_$i");child.egressReset:=er
    val mr=IO(Input(Bool())).suggestName(s"modelReset_$i");child.modelReset:=mr
    val hr=IO(chiselTypeOf(child.hostRead)).suggestName(s"hostRead_$i");child.hostRead<>hr
    val hw=IO(chiselTypeOf(child.hostWrite)).suggestName(s"hostWrite_$i");child.hostWrite<>hw
    val nr=IO(chiselTypeOf(child.nextRead)).suggestName(s"nextRead_$i");child.nextRead<>nr
    val nw=IO(chiselTypeOf(child.nextWrite)).suggestName(s"nextWrite_$i");child.nextWrite<>nw
    val tr=IO(chiselTypeOf(child.targetRead)).suggestName(s"targetRead_$i");tr<>child.targetRead
    val tw=IO(chiselTypeOf(child.targetWrite)).suggestName(s"targetWrite_$i");tw<>child.targetWrite
    val rr=IO(Output(Bool())).suggestName(s"readReady_$i");rr:=child.readReady
    val wr=IO(Output(Bool())).suggestName(s"writeReady_$i");wr:=child.writeReady
  }
}
object GenerateMultiFASEDEgressReference extends App {
  (new ChiselStage).emitVerilog(new MultiFASEDEgressReference(args(1).toInt,args(2).toInt),Array("--target-dir",args(0)))
}
