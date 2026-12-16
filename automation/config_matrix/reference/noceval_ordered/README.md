# Preserve the original DPI execution order

Use `automation/config_matrix/noceval_ordered_runtime.py` for source-backed
NoCEval runtime builds. It accepts the same arguments as `noceval_runtime.py`,
plus `--callback-order /path/to/verified/original-order/verification.json`.

The original TrafficEval C++ object shares mutable state between endpoints.
The order of simultaneous DPI calls is not specified by SystemVerilog. Moving
unchanged BlackBoxes into a literal host wrapper can change that order even
when their names and ports are preserved. The four-endpoint NoCEval01 runtime
exposed this: its complete traffic statistics matched, but it reported success
one cycle before the unchanged original simulation.

The ordering receipt must come from transparent observations of the complete
original simulations. For all nine current configs, the observed schedule is
stable on every nonreset cycle, and tracing preserves their complete original
output and seven successful/two failing reference outcomes. The ordered model
gives each original BlackBox one positive edge in that verified order. All
requests remain the same pre-edge snapshot; the native target receives the
complete response batch on its single next edge. The original RTL, C++, flit
bits, parameters, RNG and queues remain unchanged.

The wrapper stages an isolated source epoch around the existing runtime
builder. The original unordered build path and live link-only sweeps retain
their pinned sources and receipts. Linking those binaries does not establish
runtime fidelity. The ordered model also requires full native workload and
timing comparison before a new configuration is treated as runtime verified.

This preserves the observed original simulator schedule. It does not assert
that all simulators must choose that same order for the original HDL. A new
source elaboration or reference simulator needs its own ordering evidence.
