import chisel3._
import chisel3.stage.ChiselStage
import org.chipsalliance.cde.config.Parameters
import firesim.lib.nasti.NastiParameters
import midas.models._

// Adapt only the public timing-model boundary. All banking, queues, arbiters,
// cache state and counters come from the unchanged pinned upstream source.
class BankedLLCFlatIO(addrBits: Int, idBits: Int) extends Bundle {
  val targetFire = Input(Bool())
  val arValid = Input(Bool()); val arReady = Output(Bool())
  val arId = Input(UInt(idBits.W)); val arLen = Input(UInt(8.W)); val arAddr = Input(UInt(addrBits.W))
  val awValid = Input(Bool()); val awReady = Output(Bool())
  val awId = Input(UInt(idBits.W)); val awLen = Input(UInt(8.W)); val awAddr = Input(UInt(addrBits.W))
  val wValid = Input(Bool()); val wReady = Output(Bool()); val wLast = Input(Bool())
  val rRespValid = Output(Bool()); val rRespReady = Input(Bool())
  val rRespId = Output(UInt(idBits.W)); val rRespLen = Output(UInt(8.W))
  val wRespValid = Output(Bool()); val wRespReady = Input(Bool()); val wRespId = Output(UInt(idBits.W))
  val memArValid = Output(Bool()); val memArReady = Input(Bool())
  val memArId = Output(UInt(idBits.W)); val memArLen = Output(UInt(8.W)); val memArAddr = Output(UInt(addrBits.W))
  val memAwValid = Output(Bool()); val memAwReady = Input(Bool())
  val memAwId = Output(UInt(idBits.W)); val memAwLen = Output(UInt(8.W)); val memAwAddr = Output(UInt(addrBits.W))
  val memWValid = Output(Bool()); val memWReady = Input(Bool()); val memWLast = Output(Bool())
  val memRValid = Input(Bool()); val memRReady = Output(Bool()); val memRId = Input(UInt(idBits.W))
  val memBValid = Input(Bool()); val memBReady = Output(Bool()); val memBId = Input(UInt(idBits.W))
  val wayBits = Input(UInt(2.W)); val setBits = Input(UInt(4.W))
  val blockBits = Input(UInt(3.W)); val activeMSHRs = Input(UInt(4.W))
  val misses = Output(UInt(32.W)); val writebacks = Output(UInt(32.W)); val refills = Output(UInt(32.W))
  val peakMSHRs = Output(UInt(4.W))
}

class BankedLLCReference(addrBits: Int, idBits: Int, nBanks: Int, sets: Int)(implicit p: Parameters) extends Module {
  val io = IO(new BankedLLCFlatIO(addrBits, idBits))
  val np = NastiParameters(64, addrBits, idBits)
  val cfg = LatencyPipeConfig(BaseParams(maxReads = 32, maxWrites = 32, nastiKey = Some(np), llcKey = Some(LLCParams(
    sets = WRange(1, sets), banks = nBanks))))
  val cache = withClockAndReset((clock.asBool && io.targetFire).asClock, reset) {
    if (nBanks == 1) Module(new LLCModel(np, cfg)).io
    else Module(new BankedLLCModel(np, cfg, nBanks)).io
  }
  cache.req.ar.valid := io.arValid
  cache.req.ar.bits := 0.U.asTypeOf(cache.req.ar.bits)
  cache.req.ar.bits.id := io.arId; cache.req.ar.bits.len := io.arLen; cache.req.ar.bits.addr := io.arAddr
  io.arReady := cache.req.ar.ready
  cache.req.aw.valid := io.awValid
  cache.req.aw.bits := 0.U.asTypeOf(cache.req.aw.bits)
  cache.req.aw.bits.id := io.awId; cache.req.aw.bits.len := io.awLen; cache.req.aw.bits.addr := io.awAddr
  io.awReady := cache.req.aw.ready
  cache.req.w.valid := io.wValid; cache.req.w.bits := 0.U.asTypeOf(cache.req.w.bits)
  cache.req.w.bits.last := io.wLast; io.wReady := cache.req.w.ready
  cache.rResp.ready := io.rRespReady; io.rRespValid := cache.rResp.valid
  io.rRespId := cache.rResp.bits.id; io.rRespLen := cache.rResp.bits.len
  cache.wResp.ready := io.wRespReady; io.wRespValid := cache.wResp.valid; io.wRespId := cache.wResp.bits.id
  cache.memReq.ar.ready := io.memArReady; io.memArValid := cache.memReq.ar.valid
  io.memArId := cache.memReq.ar.bits.id; io.memArLen := cache.memReq.ar.bits.len; io.memArAddr := cache.memReq.ar.bits.addr
  cache.memReq.aw.ready := io.memAwReady; io.memAwValid := cache.memReq.aw.valid
  io.memAwId := cache.memReq.aw.bits.id; io.memAwLen := cache.memReq.aw.bits.len; io.memAwAddr := cache.memReq.aw.bits.addr
  cache.memReq.w.ready := io.memWReady; io.memWValid := cache.memReq.w.valid; io.memWLast := cache.memReq.w.bits.last
  cache.memRResp.valid := io.memRValid; cache.memRResp.bits := 0.U.asTypeOf(cache.memRResp.bits)
  cache.memRResp.bits.id := io.memRId; io.memRReady := cache.memRResp.ready
  cache.memWResp.valid := io.memBValid; cache.memWResp.bits := 0.U.asTypeOf(cache.memWResp.bits)
  cache.memWResp.bits.id := io.memBId; io.memBReady := cache.memWResp.ready
  cache.settings.wayBits := io.wayBits; cache.settings.setBits := io.setBits
  cache.settings.blockBits := io.blockBits; cache.settings.activeMSHRs := io.activeMSHRs
  io.misses := cache.settings.misses; io.writebacks := cache.settings.writebacks
  io.refills := cache.settings.refills; io.peakMSHRs := cache.settings.peakMSHRsUsed
}

object GenerateBankedLLCReference extends App {
  require(args.length == 5, "output addrBits idBits banks sets")
  implicit val p: Parameters = Parameters.empty
  (new ChiselStage).emitVerilog(new BankedLLCReference(args(1).toInt,args(2).toInt,args(3).toInt,args(4).toInt),
    Array("--target-dir", args(0)))
}
