# Original NoCEval source backend

The nine `constellation.test.EvalTestConfig00` through `08` configurations are
standalone NoC evaluation harnesses. `noceval_frontend.py` preserves their
original networks, queues, traffic matrices, measurement windows and acceptance
criteria. Its isolated JAR overlay replaces only the two DPI BlackBox factories
when the new FireSim harness explicitly enables the source backend.

The original `TrafficEval.v`, `TrafficEval.cpp`, parameter parser, VPI argument
handling and netrace implementation remain dependencies. `noceval_backend.py`
generates a literal RTL wrapper with the original endpoint IDs and instance
names. `source_noceval.h` executes its original positive-edge callbacks on the
native target's pre-edge requests. `noceval_cycle_coordinator.h` then publishes
the responses and grants exactly one target cycle. The native shims retain the
original response registers. Sampling a paused horizon runs no source callback
and grants no additional target credit.

The original C++ ingress callback leaves payload output arguments unwritten
when valid is false. Fresh DPI output locals are otherwise uninitialized.
`ingress_output_defaults.cc` supplies the previous payload before calling the
unchanged function. All valid flit bits still come from that function. The
invalid-payload policy has been compared against all nine complete original
network runs; it must be rechecked for additional networks whose ready logic
depends on invalid payload bits.

Build a source backend and, optionally, the actual F2 driver:

```sh
python3 automation/config_matrix/noceval_runtime.py \
  --elaboration /path/to/native/input-directory \
  --candidate /path/to/native/row/candidate \
  --output /path/to/new/runtime-directory \
  --jobs 1 --build-f2-driver
```

The candidate must have its original adjacent `result.json` and all unchanged
inputs and products. The builder recompiles that exact cell in a separate
directory with debug snapshots, checks that its functional outputs are byte
identical, and reads `goldengate.controlRegions`. Resource file lists are
compared by their complete ordered resource contents because absolute output
paths differ. `--control-snapshot` can reuse an existing exact-cell snapshot
after these same product checks.

The original GroundTest widget deliberately emits no software constructor.
This runtime explicitly installs the existing SDK `groundtest_t` driver using
the validated native register address. The address depends on the actual
PeekPoke layout; it is not a fixed constant. Other SDK bridge drivers continue
to be serviced by the production scheduler. The SDK copy also carries the
separately verified wide-poke GMP buffer release fix.

`PipeBridgeChannel.latency=1` does not establish that the target must execute
one additional cycle after its success signal is asserted. GroundTest's sticky
host register can be polled while the target is paused. Compare the first NoC
success and full reports with the unchanged original network; observe host
termination separately. The clock widget counts enqueued tokens and can lead
the physical target clock. It is not a physical-edge oracle.

The original nine default reference workloads produce seven successes and two
original maximum-latency failures (03 and 05). Preserve those failures and their
reports. A lower traffic load can pass the benchmark criteria while violating
the requested design, so criteria alone are insufficient evidence of fidelity.

The builder links but never executes an F2 binary or opens an FPGA. Driver
linking, native compilation, SDK compatibility, resource closure, hardware
fidelity and full-network runtime execution are separate evidence. The current
runtime requires a single original EvalHarness clock and a single shared
PeekPoke controller. Mixed source backends and interruption of an in-flight
credit need separate validation: a pre-edge source callback may already have
run for a pending credit, which must not be forced to completion at shutdown.
