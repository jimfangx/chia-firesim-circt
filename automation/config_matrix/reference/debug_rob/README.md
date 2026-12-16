The source-backed DebugROB adapter retains the original shared C++ queues,
512-bit writeback values, hart IDs, reset behavior and falling-edge pops. It
replaces the three nonsynthesizable DPI module types with capture/response
shims. All other DigitalTop hardware must pass `debug_rob_fidelity.py` against
the original target, including instances inside conditional FPU blocks.

Create an isolated frontend overlay from an existing matrix inventory:

```sh
python3 automation/config_matrix/debug_rob_frontend.py \
  --parent-inventory path/to/parent/inventory.json \
  --output path/to/new/frontend
```

The overlay adapts the five original Shuttle/Rocket DPI DebugROB targets and
retains every parent target record. Compile its inventory using
`chipyard_matrix.py` and a compiler with native legacy source/sink wiring,
repeated-sink routing and conditional-instance support. Compiler and SDK
receipts are required for each selected platform/options cell. The inventory
itself establishes no runtime pass.

For a completed native cell, build a source backend and isolated SDK, and
optionally link its actual F2 driver without opening an FPGA:

```sh
python3 automation/config_matrix/debug_rob_runtime.py \
  --elaboration path/to/cell/input \
  --candidate path/to/cell/row/candidate \
  --output path/to/new/runtime \
  --build-f2-driver
```

The tool checks emitted metadata, actual PeekPoke widths, original source
hashes and native product hashes. It generates one literal original RTL
module per endpoint and compiles the original `debug_rob.v` and `debug_rob.cc`
without edits. The linker wrapper initializes otherwise unspecified invalid
DPI output arguments before calling the original pop function. Valid trace
payloads retain all 774 bits. This does not promise equality to uninitialized
stack data in the original invalid payloads.

`source_backend_sdk.py` copies the SDK and adds precise-peek/chunk queries and
the matching GMP deallocation for wide pokes. The canonical SDK stays intact.
The optional driver build uses the real FireSim makefiles, generated target
header and AWS SDK. A linked driver is recorded as unexecuted.

The coordinator reads an initial precise snapshot without granting a target
step. It then publishes the preceding original pop result, credits exactly
one fastest-reference cycle, reads precise endpoint requests, and compares
clock parity against the preceding sample. Changed push endpoints use their
captured pre-edge inputs; changed pop endpoints execute their original
falling-edge behavior using post-edge reset and hart values. Original unreset
response registers retain outputs through gated-clock stalls. Reset never
clears parity history or replaces the original queue behavior.

Normal completion and profiling observe completed source callbacks without
granting another cycle. A pending abort does not force another target edge.
The factory currently accepts DebugROB source endpoints on one PeekPoke
controller. Mixed SPI/DebugROB endpoints require a shared coordinator before
they can be supported together.

Current proofs distinguish these scopes: literal source behavior and fault
controls; all three original endpoint layouts; complete nonadapter hardware
fidelity for the five F2 targets; native FAME/PeekPoke transport with wide
payloads and gated clocks; production scheduler final/profile/stop/abort/zero
paths; and actual F2 driver linking. Whole-core instruction execution,
arbitrary new clock layouts and complete platform/options matrix coverage
remain separate requirements. No FPGA execution is implied by these checks.
