The inventory initially labels synthesizable-looking named configurations as
candidates. Elaboration and compiler failures remain coverage gaps. A timeout
does not establish ineligibility.

`eligibility.py` can produce a new inventory containing narrowly proven FPGA
exclusions. It verifies the frontend, source identity, composed configurations,
input product hashes, and embedded/sidecar annotations before inspecting the
instance graph rooted at the actual circuit. It currently recognizes only the
reviewed `debug_rob.v` / `debug_rob.cc` implementation, with both inline resource
contents pinned exactly and attached to reachable external modules. Its Scala
source explicitly declares this implementation nonsynthesizable; trace and
writeback state live in C++ queues accessed through unconditional DPI calls.

Neither a `Cosim` name nor a `DebugROB` declaration alone causes exclusion.
Unreachable declarations, different implementations, resource conflicts, and
historical input identities do not establish an exclusion. A negative audit
means only that this particular exclusion was not proved; it does not establish
general synthesizability. In particular, Rocket's positive-size HardDebugROB
is a separate hardware implementation, and is not excluded by this audit.

Run the auditor against immutable elaboration caches:

```sh
python3 automation/config_matrix/eligibility.py \
  --inventory path/to/inventory.json \
  --inputs path/to/sweep/inputs \
  --output path/to/new-audit-directory
```

The output contains `audit.json` with exact resource and input evidence, plus
a derived `inventory.json` that retains every original target record and marks
only proved exclusions. Existing inventories and receipts are never rewritten.
The declared grid count is recalculated from the remaining candidates. Original
compiler failure receipts remain historical evidence, and an exclusion is not
counted as a passing compilation. A resource-source change requires reviewing
and updating the pinned catalog before another exclusion can be established.

The November 20 audit establishes this DPI exclusion for five exact original
compositions: ShuttleCosimConfig, Shuttle3WideCosimConfig,
dmiShuttleCosimConfig, GENV256D128ShuttleCosimConfig, and
MINV128D64RocketCosimConfig, all in package `chipyard`. Their trace semantics
are not preserved by simply disabling DebugROB or replacing it with constants.
Their normal synthesizable counterparts remain separate candidates.

Platform compatibility is a separate check. `platform_compatibility.py`
produces a read-only overlay for completed matrix receipts. It currently
recognizes one reviewed limitation: `BaseVitisConfig` selects
`FPGAManagedStreamEngine`, whose original constructor requires no incoming
host streams. The original `SimpleNICBridgeModule` always implements
`StreamFromHostCPU`, including under compile-time loopback. The actual
`FPGATop`/SimpleNIC constructor reference in
`reference/IncomingStreamCompatibilityReference.scala` checks both rejected
Vitis combinations and accepted F2/U250 controls, without substituting bridge
or engine logic. Constructor acceptance is not an RTL or complete compile test.

```sh
python3 automation/config_matrix/platform_compatibility.py \
  --inventory path/to/inventory.json --results path/to/sweep \
  --output path/to/new-compatibility-report.json
```

The overlay requires exact reviewed source hashes, matching frontend and input
identities, verified products and embedded annotations, a reachable annotated
SimpleNIC implementation, and the declared Vitis profile/option axes. Unknown
implementations, dead annotations, and mismatched provenance remain coverage
gaps. It records `source_platform_unsupported` separately from native failures
and flags any native success that contradicts the original source rejection.
It does not mark the configuration globally ineligible, remove cells from an
inventory, rewrite a receipt, or count an expected rejection as a passing
compilation. The target's other platforms remain in the matrix.

Host memory capacity also constrains individual target/platform pairings.
The original `FPGATop` allocator groups bridges by `memoryRegionName`, unifies
their address sets, and page-aligns each region before checking the configured
host capacity. For example, the original Radiance cluster has two striped
ports sharing a two-GiB region, while `NitefuryConfig` supplies one GiB of host
memory. The original allocator rejects this pairing. Preserve the target's
memory size and the failed native receipt; classify a source-backed capacity
rejection separately from successful compilation and global target eligibility.

`reference/HostMemoryAllocationReference.scala` invokes the complete original
`FPGATop` allocator with supplied constructor address sets. Compile the current
complete platform `Config.scala` and `CompilerConfigs.scala` alongside it when
querying platform parameters: dependency assemblies may predate the current
platform sources. In particular, the pinned upstream F2 profile provides one
64-GiB channel, while older dependency classes describe a 16-GiB channel.
An allocation reference tests allocation only; it does not establish that the
target's full RTL or runtime works on another platform. The existing
`platform_compatibility.py` overlay recognizes the reviewed NIC rule; it does
not automatically classify memory-capacity failures.

Standalone Constellation evaluation configurations have a separate reviewed
audit in `constellation_eligibility.py`. The original EvalHarness drives traffic,
handshake responses, success, and fatal signals through unconditional
`ingress_tick`/`egress_tick` DPI-C calls into C++ state. The November 22 audit
checks all nine original evaluation Configs on their original harness. It
requires reachable external instances with exact attached TrafficEval Verilog,
C++, header, and netrace resources, plus a byte-identical recompilation of the
current source Config classes. A name or failed elaboration cannot establish
an exclusion. Missing, foreign, conflicting, unknown, or dead resources remain
unresolved. Removing the traffic source would change the original workload.

```sh
python3 automation/config_matrix/constellation_eligibility.py \
  --inventory path/to/standalone/inventory.json \
  --elaborations path/to/immutable/elaboration-results.json \
  --source-check path/to/current-config-class-verification.json \
  --output path/to/new-evaluation-audit
```

The derived inventory excludes only these exact reviewed nonsynthesizable
implementations. Existing declarations remain intact, and source exclusions
are separate from successful compiler and SDK checks.

These exclusions establish that the original DPI implementation cannot be
placed directly in FPGA RTL. They do not prove that a faithful host-bridge
adaptation is impossible. Under the broader task of adding missing FireSim
bridges, keep these configurations in the adaptation backlog until their
original C++ state, timing, workload and checks have been assessed for hosting
without substitution. A missing bridge is a coverage gap, not evidence that
the source target is a tapeout-only design. Existing exclusion receipts remain
valid for their direct-placement scope and must not be counted as native passes.

The same distinction applies to SPI flash examples. Their hardware SPI
controllers are inside ChipTop, while the original file-backed flash model is
in the simulation harness. Three original configurations have been elaborated
with exact source resource and parameter checks. Their digital pad adaptations
and source-backed host runtime are now provided by `spi_flash_frontend.py` and
`spi_flash_runtime.py`; see `reference/spi_flash/README.md` for usage. They retain
the original controller and clocks, required image plusarg, capacity, read-only
and write behavior, and reset semantics. The runtime evaluates the original
flash RTL and DPI memory source, and settles final paused pins without granting
another target cycle. These adaptations need their own frontend, compiler,
SDK, source-fidelity and runtime receipts. Their existence alone is not a pass
for any untested matrix cell.

`debug_rob_source.py --output NEW_DIRECTORY` builds and checks the reviewed
original DebugROB RTL and C++ as a host component. It exercises clock phases,
state and output retention across reset, 512-bit writeback, independent harts,
FIFO matching, and 1,024 queued traces while the pop clock is held. Missing
falling-edge, truncated-writeback and high-bit hart-alias fault controls must
fail. This source component check does not change any target's direct-placement
eligibility decision.

`debug_rob_frontend.py` now supplies conditional factory dispatch and explicit
request/response shims for those five original DPI targets. The source-backed
host backend and optional F2 driver build are provided by
`debug_rob_backend.py` and `debug_rob_runtime.py`; see
`reference/debug_rob/README.md` for usage and proof scopes. The original RTL
and C++ queues remain unchanged, including full-width writeback, shared hart
state and falling-edge behavior. `debug_rob_fidelity.py` includes conditional
instances when checking all nonadapter DigitalTop definitions. Native wiring,
SDK/resource closure, source timing, actual FAME/PeekPoke transport and host
scheduler behavior require their own receipts. A source adaptation, driver
link or narrower protocol check does not pass an untested matrix cell or
establish whole-core runtime equivalence.
