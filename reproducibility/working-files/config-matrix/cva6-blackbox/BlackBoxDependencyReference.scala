import firrtl._

object BlackBoxDependencyReference extends App {
  val circuit = Parser.parse("""circuit Top :
  extmodule Clocked :
    input clock : Clock
    input a : UInt<8>
    output y : UInt<8>
    defname = Clocked
  extmodule Combinational :
    input a : UInt<8>
    output y : UInt<8>
    defname = Combinational
  module Top :
    input clock : Clock
    input a : UInt<8>
    output clocked : UInt<8>
    output combinational : UInt<8>
    inst stateful of Clocked
    inst combinationalBB of Combinational
    stateful.clock <= clock
    stateful.a <= a
    combinationalBB.a <= a
    clocked <= stateful.y
    combinational <= combinationalBB.y
""")
  val low = new LowFirrtlCompiler().compile(CircuitState(circuit, ChirrtlForm), Nil)
  val graph = new firrtl.transforms.CheckCombLoops().analyze(low)
  val outputs = Seq("clocked", "combinational")
  val rows = outputs.map(o => ujson.Obj("output" -> o, "inputs" -> ujson.Arr.from(graph("Top").getEdgeMap(o))))
  val output = new java.io.PrintWriter(args(0))
  try output.write(ujson.write(ujson.Obj("outputs" -> ujson.Arr.from(rows),
    "scope" -> "Original SFC CheckCombLoops behavior for opaque external modules; this probes the upstream graph convention, not the actual combinational behavior of any SystemVerilog module."), indent = 2)) finally output.close()
}
