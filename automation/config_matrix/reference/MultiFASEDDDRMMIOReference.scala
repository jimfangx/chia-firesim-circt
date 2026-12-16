import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import freechips.rocketchip.diplomacy._
import firesim.configs._
import firesim.lib.nasti._
import midas.models._
import midas.widgets._

class FASEDDDRMMIOReferenceIO(np: NastiParameters)(implicit p: Parameters) extends WidgetIO {
  val tNasti = Flipped(new NastiIO(np))
  val egressReq = new EgressReq(np)
  val egressResp = Flipped(new EgressResp(np))
  val fire = Input(Bool())
  val modelReset = Input(Bool())
  val hostRValid = Input(Bool()); val hostRReady = Input(Bool())
  val hostBValid = Input(Bool()); val hostBReady = Input(Bool())
  val hostRResp = Input(UInt(2.W)); val hostBResp = Input(UInt(2.W))
  val relaxed = Output(Bool())
}

// Complete original timing/LLC models and Widget.attachIO/genCRFile. Target
// requests, functional responses, targetFire and host response observations are
// explicit cuts. The two error registers below are verbatim original source.
class FASEDDDRMMIOReferenceWidget(np: NastiParameters)(implicit p: Parameters) extends Widget {
  lazy val module = new WidgetImp(this) {
    val io = IO(new FASEDDDRMMIOReferenceIO(np))
    val model = withClockAndReset((clock.asUInt & io.fire.asUInt).asBool.asClock, io.modelReset) {
      p(MemModelKey).elaborate()
    }
    model.io.tNasti <> io.tNasti
    io.egressReq <> model.io.egressReq
    model.io.egressResp <> io.egressResp
    val funcModelRegs = Wire(new FuncModelProgrammableRegs)
    io.relaxed := funcModelRegs.relaxFunctionalModel
    val toHostDRAM = new {
      val r = Wire(Decoupled(new NastiReadDataChannel(np)))
      val b = Wire(Decoupled(new NastiWriteResponseChannel(np)))
    }
    toHostDRAM.r.bits := 0.U.asTypeOf(toHostDRAM.r.bits)
    toHostDRAM.b.bits := 0.U.asTypeOf(toHostDRAM.b.bits)
    toHostDRAM.r.valid := io.hostRValid; toHostDRAM.r.ready := io.hostRReady
    toHostDRAM.b.valid := io.hostBValid; toHostDRAM.b.ready := io.hostBReady
    toHostDRAM.r.bits.resp := io.hostRResp; toHostDRAM.b.bits.resp := io.hostBResp
    val rrespError = RegEnable(toHostDRAM.r.bits.resp, 0.U, toHostDRAM.r.bits.resp =/= 0.U && toHostDRAM.r.fire)
    val brespError = RegEnable(toHostDRAM.r.bits.resp, 0.U, toHostDRAM.b.bits.resp =/= 0.U && toHostDRAM.b.fire)
    attachIO(model.io.mmReg)
    attachIO(funcModelRegs)
    attach(rrespError, "rrespError", ReadOnly, substruct = false)
    attach(brespError, "brespError", ReadOnly, substruct = false)
    genCRFile()
    def genHeader(base: BigInt, memoryRegions: Map[String, BigInt], sb: StringBuilder): Unit = ()
  }
}

class MultiFASEDDDRMMIOReference(count: Int, kind: String, bits: Int) extends Module {
  require(count > 0 && count <= 8)
  require(Set("fcfs", "fcfs-llc", "frfcfs", "frfcfs-llc").contains(kind))
  val llc = kind.endsWith("-llc")
  for (i <- 0 until count) {
    val ids = if (llc) Seq(4, 7, 3, 8, 6, 5, 4, 3) else Seq(4, 7, 1, 2, 6, 5, 4, 16)
    val np = NastiParameters(Seq(64, 128, 32, 8, 256, 64, 16, 128)(i),
      Seq(35, 32, 40, 33, 36, 42, 35, 32)(i), ids(i))
    val flight = Seq(1, 10, 17, 33, 2, 8, 32, 4)(i)
    implicit val p: Parameters = DRAMOrganizationParameters(bits, kind.startsWith("fcfs"), llc).alterPartial {
      case junctions.NastiKey => np
      case CtrlNastiKey => NastiParameters(32, 32, 12)
      case FasedAXI4Edge => Some(AXI4EdgeSummary(8, 8, Some(if (flight == 10) 1 else 2),
        Some(flight), Seq(AddressSet(BigInt(0), (BigInt(1) << (np.addrBits - 1)) - 1))))
    }
    val child = Module(LazyModule(new FASEDDDRMMIOReferenceWidget(np)).module)
    val ctrl = IO(Flipped(new NastiIO(p(CtrlNastiKey)))).suggestName(s"ctrl_$i"); child.io.ctrl <> ctrl
    val req = IO(chiselTypeOf(child.io.tNasti)).suggestName(s"model_${i}_tNasti"); child.io.tNasti <> req
    val erq = IO(chiselTypeOf(child.io.egressReq)).suggestName(s"model_${i}_egressReq"); erq <> child.io.egressReq
    val ers = IO(chiselTypeOf(child.io.egressResp)).suggestName(s"model_${i}_egressResp"); child.io.egressResp <> ers
    val fire = IO(Input(Bool())).suggestName(s"fire_$i"); child.io.fire := fire
    val mr = IO(Input(Bool())).suggestName(s"modelReset_$i"); child.io.modelReset := mr
    val rv = IO(Input(Bool())).suggestName(s"hostRValid_$i"); child.io.hostRValid := rv
    val rr = IO(Input(Bool())).suggestName(s"hostRReady_$i"); child.io.hostRReady := rr
    val bv = IO(Input(Bool())).suggestName(s"hostBValid_$i"); child.io.hostBValid := bv
    val br = IO(Input(Bool())).suggestName(s"hostBReady_$i"); child.io.hostBReady := br
    val rp = IO(Input(UInt(2.W))).suggestName(s"hostRResp_$i"); child.io.hostRResp := rp
    val bp = IO(Input(UInt(2.W))).suggestName(s"hostBResp_$i"); child.io.hostBResp := bp
    val relaxed = IO(Output(Bool())).suggestName(s"relaxed_$i"); relaxed := child.io.relaxed
  }
}

object GenerateMultiFASEDDDRMMIOReference extends App {
  require(args.length == 4)
  (new ChiselStage).emitVerilog(new MultiFASEDDDRMMIOReference(args(1).toInt, args(2), args(3).toInt),
    Array("--target-dir", args(0)))
}
