import chisel3._
import chisel3.util._
import chisel3.stage.ChiselStage
import junctions._
import firesim.lib.nasti.NastiParameters

// Original NastiRouter and its complete error responder, queue/trackers and
// response arbiters. Native/reference share only explicit allocated ranges.
class FPGAManagedControlRouterReference(addressBits: Int, idBits: Int,
    regions: Seq[(BigInt, BigInt)]) extends Module {
  val parameters = NastiParameters(32, addressBits, idBits)
  val io = IO(new NastiRouterIO(parameters, regions.size))
  val router = Module(new NastiRouter(parameters, regions.size,
    addr => VecInit(regions.map { case (start, size) => addr >= start.U && addr < (start + size).U }).asUInt))
  io <> router.io
}
object GenerateFPGAManagedControlRouterReference extends App {
  require(args.length == 4, "directory address-bits id-bits regions-tsv")
  val source = scala.io.Source.fromFile(args(3))
  val regions = try source.getLines().filter(_.nonEmpty).map { line =>
    val fields = line.split("\\t"); require(fields.length == 3)
    BigInt(fields(1)) -> BigInt(fields(2))
  }.toVector finally source.close()
  (new ChiselStage).emitVerilog(new FPGAManagedControlRouterReference(args(1).toInt,
    args(2).toInt, regions), Array("--target-dir", args(0)))
}
