Standalone target configurations
===============================

`constellation_matrix.py` expands the declaration inventory beyond Chipyard
and Rocket-system configurations. It discovers concrete no-argument Config
classes through the pinned frontend's actual superclass chains and maps them
to their original Constellation native, TileLink, or AXI4 test harness.

`reference/ConstellationFireSimHarness.scala` instantiates those original
harnesses with their original Parameters. It adds the single-domain rational
clock, reset, and peek-poke infrastructure and connects the original success
signal to GroundTestBridge. The source tests have no absolute clock frequency;
the wrapper preserves their 1:1 clock relationship. `RequireSyncReset` preserves
the synchronous reset type of the original top-level harness when it is nested.
Traffic generators, checks, topology, plusargs, and success reductions remain
in the original harness implementation.

```sh
python3 automation/config_matrix/constellation_matrix.py inventory \
  --parent path/to/control-inventory/inventory.json \
  --frontend path/to/isolated/frontend-with-wrappers.jar \
  --output path/to/new-standalone-inventory

python3 automation/config_matrix/constellation_matrix.py run \
  --inventory path/to/new-standalone-inventory/inventory.json \
  --compiler path/to/frozen/goldengate-circt --output path/to/new-run \
  --target constellation.test.TestConfig00 --platform f2 --baseline --jobs 1
```

The November 22 declaration inventory contains 83 native, 17 TileLink, and four
AXI4 candidates with this harness mapping. Candidate status requires actual
elaboration and compiler verification for each target; a working wrapper is
not a pass for every target. Paired original/adapted elaborations additionally
check reachable target definitions and bridge connections.

The original declaration inventory retains nine unresolved evaluation
configurations because their source harness uses simulator-backed traffic
generators. `constellation_eligibility.py` audits original EvalHarness
elaborations before deriving a separate inventory with source-proven
nonsynthesizable implementations excluded. The November 22 audit establishes
the exact reviewed TrafficEval DPI implementation for all nine original
configurations. It verifies reachable external instances, all five attached
resource contents, current source Config class bytes, and input hashes.
Unknown, missing, conflicting, or unreachable implementations do not establish
an exclusion. Exclusions do not count as passing compilations, and existing
inventories and failure receipts remain unchanged.

The runner requires explicit supported target selections. Seven argument-taking declarations remain separately recorded
as composition fragments; their numeric parameter choices are still pending.
The inherited compiler axes, platform list, and full requested matrix scope
are unchanged by this standalone inventory.

`noceval_frontend.py` supplies a separate source-backed FireSim adaptation for
all nine original evaluation configurations. Its child inventory readmits
them without changing the direct-placement exclusion receipts above. The
adapter retains every original NoC, queue, parameter and check, and exposes
the original traffic-generator DPI endpoints through PeekPoke channels.
`noceval_fidelity.py` checks all nonadapter definitions and configurations.

Build the host backend with `noceval_runtime.py`, passing the independently
verified original callback order through its required `--callback-order`
argument. It dispatches to `noceval_ordered_runtime.py`: simultaneous original
callbacks share C++ state and RNG state, so merely preserving endpoint names
does not preserve their behavior. The runtime commits source fatal results
only after their corresponding native target edge, then stops before issuing
another callback or target step. Original latency failures remain failed
workloads. Source replay, native transport, SDK/resource checks and individual
platform/option compilations require separate receipts; a backend build alone
does not pass them. See `reference/noceval_ordered/fatal-retirement.md` for
failure retirement and proof scopes.
