#!/usr/bin/env python3
"""Extract unchanged FASED token/counter source cones into an observable wrapper.

This intentionally cuts at timing and ingress/egress readiness. It is not a
reference for the complete FASED ingress, timing, or memory-master pipeline.
"""
import argparse
import hashlib
import json
from pathlib import Path


def generate(root, output):
    source = root / 'sims/firesim/sim/midas/src/main/scala/midas/models/dram/FASEDMemoryTimingModel.scala'
    text = source.read_text()
    def block(start, end):
        a = text.index(start)
        b = text.index(end, a)
        return text[a:b]
    blocks = {
        'counters': block('    val hOutstandingReads = SatUpDownCounter', '    // By default, disallow'),
        'token_gate': block('    val ingressReady =', '    val gate = Module'),
        'token_wiring': block('    hPort.toHost.hReady', '    // Connect target-level signals'),
        'resets': block('    ingress.reset     :=', '    if (cfg.params.localHCycleCount)'),
        'host_status': block('    ingress.io.host_mem_idle', '    ingress.io.relaxed'),
    }
    prefix = '''import chisel3._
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
'''
    suffix = '''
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
'''
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(prefix + '\n'.join(blocks.values()) + suffix)
    return {'source': str(source), 'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'source_blocks': blocks, 'output': str(output),
            'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
            'scope': 'Original SatUpDownCounter modules and verbatim FASED host-counter/token/reset cones; cut at timing and ingress/egress readiness. Not complete FASED hardware.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--provenance', type=Path, required=True)
    args = parser.parse_args()
    record = generate(args.root.resolve(), args.output.resolve())
    args.provenance.write_text(json.dumps(record, indent=2) + '\n')
