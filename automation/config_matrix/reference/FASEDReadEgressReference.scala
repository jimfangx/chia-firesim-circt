import chisel3.stage.ChiselStage
import firesim.lib.nasti.NastiParameters

// Compile this alongside the current EgressUnit.scala and widgets/Lib.scala.
// Arguments: output directory, data bits, physical requests, beats/request,
// requests/virtual ID. The actual ReadEgress chooses its translation branch.
object GenerateFASEDReadEgressReference extends App {
  require(args.length == 5)
  val dataBits = args(1).toInt
  val maxRequests = args(2).toInt
  val maxReqLength = args(3).toInt
  val idReuse = args(4).toInt
  (new ChiselStage).emitVerilog(
    new midas.models.ReadEgress(
      NastiParameters(dataBits, 33, 4), maxRequests, maxReqLength, idReuse),
    Array("--target-dir", args(0)))
}
