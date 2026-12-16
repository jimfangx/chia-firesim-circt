import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy.AddressSet
import firesim.lib.nasti.NastiParameters
import midas.models._

// Complete original ingress modules: AW/W/AR queues, credits, transaction order,
// host issue policy, write-data state and original deadlock assertions.
class MultiFASEDIngressReference(count: Int, base: Int) extends Module {
  for(i <- 0 until count) {
    val params=NastiParameters(if(i%2==0)64 else 128,32+i%5,if(i%2==0)4 else 7)
    val flight=Seq(1,3,10,17,33,2,8,16)(i%8)
    val beats=Seq(1,3,8,17,4,2,16,5)(i%8)
    implicit val p: Parameters=Parameters.empty.alterPartial {
      case FasedAXI4Edge => Some(AXI4EdgeSummary(8,beats,Some(1),Some(flight),Seq(AddressSet(BigInt(1)<<31,(BigInt(1)<<28)-1))))
    }
    val cfg=LatencyPipeConfig(BaseParams(maxReads=base,maxWrites=base))
    val child=Module(new IngressModule(params,cfg))
    val target=IO(chiselTypeOf(child.io.nastiInputs)).suggestName(s"ingress_$i");child.io.nastiInputs<>target
    val host=IO(chiselTypeOf(child.io.nastiOutputs)).suggestName(s"requests_$i");host<>child.io.nastiOutputs
    val relaxed=IO(Input(Bool())).suggestName(s"relaxed_$i");child.io.relaxed:=relaxed
    val idle=IO(Input(Bool())).suggestName(s"hostMemIdle_$i");child.io.host_mem_idle:=idle
    val flightIn=IO(Input(Bool())).suggestName(s"hostReadInflight_$i");child.io.host_read_inflight:=flightIn
    val flush=IO(Input(Bool())).suggestName(s"queueReset_$i");child.reset:=flush
  }
}
object GenerateMultiFASEDIngressReference extends App {
  (new ChiselStage).emitVerilog(new MultiFASEDIngressReference(args(1).toInt,args(2).toInt),Array("--target-dir",args(0)))
}
