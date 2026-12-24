import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.util.DecoupledHelper
import firesim.lib.nasti._
import firesim.lib.bridgeutils._
import firesim.lib.bridges.FASEDTargetIO
import midas.widgets._

// Only adapters and observation ports are defined here. The counter, gate,
// handshake, payload and reset statements below are extracted verbatim.
class FASEDTokenCounterReference(index: Int, base: Int) extends Module {
  implicit val p: Parameters = Parameters.empty
  val params = NastiParameters(if(index%2==0)64 else 128,32+index%5,if(index%2==0)4 else 7)
  private val limit = math.min(base,Seq(1,3,10,17,33,2,8,16)(index%8))
  private val cfg = new { val maxReads=limit; val maxWrites=limit }
  val hPort = IO(HostPort(new FASEDTargetIO(params)))
  val toHostDRAM = IO(Input(new NastiIO(params)))
  val tNasti = hPort.hBits.axi4
  val tReset = hPort.hBits.reset
  val readiness = IO(new Bundle { val readValid=Input(Bool());val writeValid=Input(Bool()) })
  val ingressPort = IO(new Bundle {
    val hReady=Input(Bool());val hValid=Output(Bool())
    val hBits=Output(new Bundle {
      val aw=Valid(chiselTypeOf(tNasti.aw.bits));val w=Valid(chiselTypeOf(tNasti.w.bits));val ar=Valid(chiselTypeOf(tNasti.ar.bits))
    })
  })
  val hostMemIdle=IO(Output(Bool()));val hostReadInflight=IO(Output(Bool()))
  val ingressReset=IO(Output(Bool()));val readEgressReset=IO(Output(Bool()));val writeEgressReset=IO(Output(Bool()))
  val timing=IO(new NastiIO(params));val modelReset=IO(Output(Bool()))
  val ingress = new {
    val io=new { val nastiInputs=ingressPort;val host_mem_idle=hostMemIdle;val host_read_inflight=hostReadInflight }
    val reset=ingressReset
  }
  val readEgress = new { val io=new { val resp=new { val hValid=readiness.readValid } };val reset=readEgressReset }
  val writeEgress = new { val io=new { val resp=new { val hValid=readiness.writeValid } };val reset=writeEgressReset }
  val model = new { val tNasti=timing;val reset=modelReset }
    val hOutstandingReads = SatUpDownCounter(cfg.maxReads)
    hOutstandingReads.inc := toHostDRAM.ar.fire
    hOutstandingReads.dec := toHostDRAM.r.fire && toHostDRAM.r.bits.last
    hOutstandingReads.max := cfg.maxReads.U
    val hOutstandingWrites = SatUpDownCounter(cfg.maxWrites)
    hOutstandingWrites.inc := toHostDRAM.aw.fire
    hOutstandingWrites.dec := toHostDRAM.b.fire
    hOutstandingWrites.max := cfg.maxWrites.U

    val host_mem_idle = hOutstandingReads.empty && hOutstandingWrites.empty

    val ingressReady = ingress.io.nastiInputs.hReady
    // 3: Egress unit has produced the payloads for read response channel
    val rReady       = readEgress.io.resp.hValid
    // 4: Egress unit has produced the payloads for write response channel
    val bReady       = writeEgress.io.resp.hValid
    // 5: If targetReset is asserted the host-memory system must first settle
    val tResetReady  = (!tReset || host_mem_idle)

    // decoupled helper fire currently doesn't support directly passing true/false.B as exclude
    val tFireHelper =
      DecoupledHelper(hPort.toHost.hValid, hPort.fromHost.hReady, ingressReady, bReady, rReady, tResetReady)

    val targetFire = tFireHelper.fire()


    hPort.toHost.hReady           := tFireHelper.fire()
    hPort.fromHost.hValid         := tFireHelper.fire()
    ingress.io.nastiInputs.hValid := tFireHelper.fire(ingressReady)

    model.tNasti                          <> tNasti
    model.reset                           := tReset
    // Connect up aw to ingress and model
    ingress.io.nastiInputs.hBits.aw.valid := tNasti.aw.fire
    ingress.io.nastiInputs.hBits.aw.bits  := tNasti.aw.bits

    // Connect ar to ingress and model
    ingress.io.nastiInputs.hBits.ar.valid := tNasti.ar.fire
    ingress.io.nastiInputs.hBits.ar.bits  := tNasti.ar.bits

    // Connect w to ingress and model
    ingress.io.nastiInputs.hBits.w.valid := tNasti.w.fire
    ingress.io.nastiInputs.hBits.w.bits  := tNasti.w.bits


    ingress.reset     := reset.asBool || tReset && tFireHelper.fire(ingressReady)
    readEgress.reset  := reset.asBool || tReset && targetFire
    writeEgress.reset := reset.asBool || tReset && targetFire


    ingress.io.host_mem_idle      := host_mem_idle
    ingress.io.host_read_inflight := !hOutstandingReads.empty

  val targetFirePort=IO(Output(Bool())).suggestName("fireResult");targetFirePort:=targetFire
  val readCount=IO(Output(chiselTypeOf(hOutstandingReads.value)));readCount:=hOutstandingReads.value
  val writeCount=IO(Output(chiselTypeOf(hOutstandingWrites.value)));writeCount:=hOutstandingWrites.value
}
class MultiFASEDTokenCounterReference(count: Int,base: Int) extends Module {
  for(i <- 0 until count) {
    val child=Module(new FASEDTokenCounterReference(i,base))
    val h=IO(chiselTypeOf(child.hPort)).suggestName(s"hPort_$i");child.hPort<>h
    val t=IO(chiselTypeOf(child.timing)).suggestName(s"timing_$i");t<>child.timing
    val in=IO(chiselTypeOf(child.ingressPort)).suggestName(s"ingress_$i");in<>child.ingressPort
    val r=IO(chiselTypeOf(child.readiness)).suggestName(s"readiness_$i");child.readiness<>r
    val tx=IO(chiselTypeOf(child.toHostDRAM)).suggestName(s"transactions_$i");child.toHostDRAM<>tx
    val fire=IO(Output(Bool())).suggestName(s"targetFire_$i");fire:=child.targetFirePort
    val ir=IO(Output(Bool())).suggestName(s"ingressReset_$i");ir:=child.ingressReset
    val er=IO(Output(Bool())).suggestName(s"egressReset_$i");er:=child.readEgressReset
    val wr=IO(Output(Bool())).suggestName(s"writeEgressReset_$i");wr:=child.writeEgressReset
    val mr=IO(Output(Bool())).suggestName(s"modelReset_$i");mr:=child.modelReset
    val idle=IO(Output(Bool())).suggestName(s"hostMemIdle_$i");idle:=child.hostMemIdle
    val flight=IO(Output(Bool())).suggestName(s"hostReadInflight_$i");flight:=child.hostReadInflight
    val rc=IO(Output(chiselTypeOf(child.readCount))).suggestName(s"readCount_$i");rc:=child.readCount
    val wc=IO(Output(chiselTypeOf(child.writeCount))).suggestName(s"writeCount_$i");wc:=child.writeCount
  }
}
object GenerateMultiFASEDTokenCounterReference extends App {
  (new ChiselStage).emitVerilog(new MultiFASEDTokenCounterReference(args(1).toInt,args(2).toInt),Array("--target-dir",args(0)))
}
