// See LICENSE for license details.
package configmatrix

import org.chipsalliance.cde.config.{Config, Parameters}
import freechips.rocketchip.devices.debug.DebugModuleKey
import freechips.rocketchip.devices.tilelink.{BootROMLocated, MaskROMLocated}
import freechips.rocketchip.subsystem._
import freechips.rocketchip.tile.XLen

/** Read actual architecture Parameters without elaborating or changing hardware. */
object LibraryConfigParameters extends App {
  def encode(value: Any): ujson.Value = value match {
    case null => ujson.Null
    case v: String => ujson.Str(v)
    case v: Boolean => ujson.Bool(v)
    case v: BigInt => ujson.Str(v.toString)
    case v: Int => ujson.Num(v)
    case v: Long => ujson.Str(v.toString)
    case v: Double => ujson.Num(v)
    case v: Float => ujson.Num(v.toDouble)
    case v: Seq[_] => ujson.Arr.from(v.map(encode))
    case v: Map[_, _] => ujson.Obj.from(v.toSeq.map { case (key, item) => key.toString -> encode(item) }.sortBy(_._1))
    case v: Product => ujson.Obj("type" -> v.productPrefix,
      "fields" -> ujson.Obj.from(v.productElementNames.zip(v.productIterator).map {
        case (key, item) => key -> encode(item)
      }))
    case v => ujson.Obj("type" -> v.getClass.getName)
  }
  def snapshot(p: Parameters): ujson.Value = {
    val locations = p(PossibleTileLocations).distinct
    ujson.Obj(
      "tiles" -> ujson.Arr.from(locations.map(loc => ujson.Obj(
        "location" -> encode(loc), "tiles" -> encode(p(TilesLocated(loc))),
        "clusters" -> encode(p(ClustersLocated(loc)))))),
      "numTiles" -> p(NumTiles),
      "extMem" -> encode(p(ExtMem)), "extBus" -> encode(p(ExtBus)),
      "extIn" -> encode(p(ExtIn)), "sbus" -> encode(p(SystemBusKey)),
      "mbus" -> encode(p(MemoryBusKey)), "pbus" -> encode(p(PeripheryBusKey)),
      "cbus" -> encode(p(ControlBusKey)), "fbus" -> encode(p(FrontBusKey)),
      "bootROM" -> encode(p(BootROMLocated(InSubsystem))),
      "maskROM" -> encode(p(MaskROMLocated(InSubsystem))),
      "debugWithoutClockGate" -> encode(p(DebugModuleKey).map(_.copy(clockGate=false))))
  }
  for (name <- scala.io.Source.fromFile(args(0)).getLines().filter(_.nonEmpty)) {
    try {
      val source = Class.forName(name).getConstructor().newInstance().asInstanceOf[Config]
      val adapted = new Config(new WithLibraryFireSimClocking ++ source)
      val original = snapshot(source)
      val actual = snapshot(adapted)
      require(original == actual, s"Adapter changed architectural Parameters: $name")
      println(ujson.write(ujson.Obj("name" -> name, "status" -> "parameters_verified",
        "architecture" -> original, "onlyAllowedDebugChange" -> "clockGate=false")))
    } catch {
      case error: Throwable => println(ujson.write(ujson.Obj("name" -> name,
        "status" -> "parameter_error", "error" -> error.toString)))
    }
  }
}
