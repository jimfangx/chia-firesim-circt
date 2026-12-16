// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.Parameters
import firesim.lib.nasti.NastiParameters
import freechips.rocketchip.diplomacy.AddressSet
import junctions.NastiKey
import midas.models.{AXI4EdgeSummary, BaseConfig, BaseParams, FasedAXI4Edge, TimingModel}

// Use the actual original BaseConfig methods for optional edge/flight/reuse
// combinations in both declared native functional-model capacity profiles.
object GenerateFASEDOptionalEdgeReference extends App {
  val rows = for {
    bits <- Seq(1, 12, 32, 40)
    capacity <- Seq(16, 32)
    mode <- Seq("none", "unbounded", "flight-one", "reuse-two", "bounded")
  } yield {
    val reuse = mode match {
      case "reuse-two" => Some(2)
      case "bounded" => Some(3)
      case _ => None
    }
    val flight = mode match {
      case "flight-one" => Some(1)
      case "bounded" => Some(7)
      case _ => None
    }
    val edge = Option.when(mode != "none")(
      AXI4EdgeSummary(8, 16, reuse, flight, Seq(AddressSet(0, (BigInt(1) << bits) - 1))))
    implicit val p: Parameters = Parameters.empty.alterPartial {
      case NastiKey => NastiParameters(64, bits, 4)
      case FasedAXI4Edge => edge
    }
    val config = new BaseConfig {
      def params = BaseParams(capacity, capacity)
      def elaborate()(implicit p: Parameters): TimingModel =
        throw new IllegalStateException("Parameter-only reference does not elaborate hardware")
    }
    ujson.Obj("addr_bits" -> bits, "capacity" -> capacity, "edge" -> mode,
      "id_reuse" -> reuse.map(ujson.Num(_)).getOrElse(ujson.Null),
      "max_flight" -> flight.map(ujson.Num(_)).getOrElse(ujson.Null),
      "max_reads" -> config.maxReads, "max_writes" -> config.maxWrites,
      "read_beats" -> config.maxReadLength, "write_beats" -> config.maxWriteLength,
      "read_per_id" -> config.maxReadsPerID, "write_per_id" -> config.maxWritesPerID,
      "address" -> ujson.Arr.from(config.targetAddressSpace.map(a =>
        ujson.Obj("base" -> a.base.toString, "mask" -> a.mask.toString))))
  }
  println(ujson.write(rows, indent=2))
}
