// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.Parameters
import firesim.lib.nasti.NastiParameters
import junctions.NastiKey
import midas.models.{BaseConfig, BaseParams, FasedAXI4Edge, TimingModel}

// Queries the original BaseConfig methods, not a reconstruction of their rules.
object GenerateFASEDDefaultEdgeReference extends App {
  val rows = for {
    bits <- Seq(1, 12, 32, 40)
    limits <- Seq((1, 1), (16, 16), (32, 32), (32, 16))
    cap <- Seq(None, Some(3))
  } yield {
    implicit val p: Parameters = Parameters.empty.alterPartial {
      case NastiKey => NastiParameters(64, bits, 4)
      case FasedAXI4Edge => None
    }
    val config = new BaseConfig {
      def params = BaseParams(limits._1, limits._2,
        maxReadsPerID = cap, maxWritesPerID = cap)
      def elaborate()(implicit p: Parameters): TimingModel =
        throw new IllegalStateException("Parameter-only reference does not elaborate hardware")
    }
    ujson.Obj("addr_bits" -> bits, "configured_reads" -> limits._1,
      "configured_writes" -> limits._2, "per_id_cap" -> cap.map(ujson.Num(_)).getOrElse(ujson.Null),
      "max_reads" -> config.maxReads, "max_writes" -> config.maxWrites,
      "read_beats" -> config.maxReadLength, "write_beats" -> config.maxWriteLength,
      "read_per_id" -> config.maxReadsPerID, "write_per_id" -> config.maxWritesPerID,
      "address" -> ujson.Arr.from(config.targetAddressSpace.map(a =>
        ujson.Obj("base" -> a.base.toString, "mask" -> a.mask.toString))))
  }
  println(ujson.write(rows, indent=2))
}
