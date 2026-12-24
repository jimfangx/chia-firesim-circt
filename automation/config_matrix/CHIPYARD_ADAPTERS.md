Source-specific Chipyard adaptations
===================================

`chipyard_matrix.py` preserves source-specific standalone harness behavior while
leaving existing runners and inventories unchanged. It retains every parent
target record, changes only the named recipes below, and verifies both ordinary
declaration sources and pinned isolated-frontend source snapshots.

| Original configuration | Composition |
| --- | --- |
| `CustomIOChipTopRocketConfig` | Retain the original `CustomIOCellParams` above default FireSim IO models. Keep the original custom ChipTop and its input/output cells. |
| `LLCChipletConfig` | Give the original standalone credited-SerialTL tieoff priority over the default TSI binder. A no-argument wrapper invokes the unchanged source binder. |
| `UARTTSIRocketConfig` | Replace the original raw UART adapter with UARTBridge on its original harness sampling clock. Retain the original SerialTL tieoff and 2 MHz target clocks. |
| `GPIORocketConfig` | Use the separately source-validated digital GPIO pin model and one PeekPoke controller, preserving the GPIO peripheral, input-enable gating, and all output controls. |

These are standalone recipes. The LLC tieoff is not a replacement for connected
chiplet links in a multichip design. The UART-TSI recipe preserves raw UART;
`ChipBringupHostConfig` uses its separate existing SimTSI-to-UART adaptation,
which retains UARTToSerial and SerialWidthAdapter hardware.

The original custom ChipTop also contains a stale, otherwise unused Scala
lookup using `interface testchipip.CanHavePeripheryTLSerial`. The actual
interface is in `testchipip.serdes`. `standalone_frontend.py` repairs only that
lookup to use the actual typed interface key. It builds a separate reference
that disables only the unused lookup for hardware comparisons. All original
custom cell, ChipTop, and UART hardware source statements remain intact.

Start from an existing built frontend and its matching inventory. The utility
reuses a pinned Scala compiler invocation and does not rebuild target generators
or replace the parent JAR:

```sh
python3 automation/config_matrix/standalone_frontend.py \
  --base path/to/existing/frontend.jar \
  --compile-command path/to/scalac-command.json \
  --output path/to/new-standalone-frontend

python3 automation/config_matrix/chipyard_matrix.py inventory \
  --parent path/to/existing/inventory.json \
  --frontend-receipt path/to/new-standalone-frontend/repaired/frontend-build.json \
  --output path/to/new-adapter-inventory

python3 automation/config_matrix/chipyard_matrix.py run \
  --inventory path/to/new-adapter-inventory/inventory.json \
  --compiler path/to/frozen/goldengate-circt --output path/to/new-run \
  --target chipyard.UARTTSIRocketConfig --platform f2 --baseline --jobs 1
```

The compiler invocation JSON has a `command` array containing Java/scalac,
classpath, plugin and compiler flags, followed by `-d` and source paths. The
utility replaces only the target classpath, output directory, and sources.
The base frontend must already contain its working FireSim/Chipyard classes,
including the existing GPIO adapter used by that recipe. Inventory creation
checks every added recipe's actual public JVM no-argument constructor.

`extended_matrix.py inventory` and `control_matrix.py inventory` can extend this
inventory with the host-ID-reuse and control-address axes. Execute the derived
inventory with `chipyard_matrix.py run` so all overlay source pins remain
verified. Source clock ratios, physical platform capacities, target memory
apertures, and target interfaces are retained; failures and platform guards
are recorded separately from successful compiler and SDK checks.

`hardware_fidelity.py` compares complete reachable frontend module definitions
and instance graphs while removing only source locations. It does not normalize
types, widths, statements, constants, clock/reset behavior, or names. These
structural checks, raw UART/serial connections, logical clock ratios, original
bridge constructors, native compilation, and actual SDK compilation have
separate receipts. An adapted inventory declares work; it does not imply that
its complete platform/option crossbar has passed.

`TacitShuttleConfig` enables the core trace ingress interface. Shuttle originally
left its `ctx` output unconnected, so native initialization checking rejected
the design. `ShuttleCore` now drives that field from `csr.io.ptbr.asid`, matching
Rocket's existing trace-context convention. The connection follows the existing
trace ingress groups; the processor, encoder, trace sinks and all other wiring
remain intact. Initialization validation stays enabled.

An existing assembly retains its old compiled class until rebuilt. To construct
an isolated frontend from the repaired canonical source:

```sh
python3 automation/config_matrix/tacit_frontend.py \
  --base path/to/existing/frontend.jar \
  --compile-command path/to/scalac-command.json \
  --parent-inventory path/to/existing/inventory.json \
  --output path/to/new-tacit-frontend
```

The helper compiles canonical ShuttleCore and Tacit Config sources in a mirrored
source directory, preserving their original relative Scala filenames. It
checks class entry compatibility before publishing the overlay; only
`ShuttleCore.class` may differ, and every other class/resource byte remains
unchanged. The optional parent inventory retains all target records, recipes,
platforms and compiler axes. The original assembly and canonical sources are
not modified by this helper.

The class entry check alone does not prove hardware preservation. Source/JAR
reconciliation, complete frontend module/annotation comparisons, current
compiler rejection of the original missing output, successful native recovery,
SDK/resource checks and full RTL consumers are separate validation steps.
For the tested source repair, ordinary Shuttle and TacitRocket preserve all
generated hardware; TacitShuttle adds only the direct context connections.

`debug_rob_observers.py` creates an immutable child inventory and cached
annotation overlay for the five original DebugROB configurations. Their
AutoCounter annotations are generated from cover statements, so an explicit
`TLFIFOFixer` module selector activates the ten existing reachable events.
Enabling AutoCounter alone does not select these events.

Each selected module contains two groups of five events with matching display
labels. The original SFC AutoCounter widget uses each label in its MMIO register
names, and `MCRFileMap.allocate` rejects duplicate names. The overlay appends
the original signal reference to every colliding label. It retains all ten
events, their expressions, clocks, resets, operation types and descriptions;
all original module bodies remain byte-identical. Spaces in the labels remain
intact. The overlay records every label change and pins the original inputs.

```sh
python3 automation/config_matrix/debug_rob_observers.py \
  --parent path/to/debug-rob/inventory.json \
  --baseline path/to/audited/debug-rob-all50 \
  --output path/to/new-observer-inputs
```

Copy the resulting `inputs` directory into a fresh matrix output directory,
then run `chipyard_matrix.py run` with the child `inventory.json`. The baseline
argument requires its completed `all50-verification.json` and original cached
elaborations. The overlay receipt proves annotation and hardware preservation;
native compilation, nonempty CSV/Printf activation, assertion activation,
disabled-product identity, SDK compilation and resource closure remain separate
checks. A selected or renamed annotation alone establishes none of those passes.

For Tacit targets, `tacit_observers.py` applies the same annotation-only policy
to an independently audited 20-cell baseline:

```sh
python3 automation/config_matrix/tacit_observers.py \
  --parent path/to/tacit/inventory.json \
  --baseline path/to/tacit-all20 \
  --output path/to/new-tacit-observer-inputs
```

The baseline must contain `all20-verification.json` and its completed Rocket
and Shuttle platform row directories. The helper selects each target's
existing reachable `TLFIFOFixer` events and preserves their expressions,
clocks, resets and descriptions. All original hardware bodies remain
byte-identical. Copy its `inputs` into a fresh matrix output and run the child
inventory. Actual nonempty CSV/Printf instrumentation, synthesized assertions,
disabled-product identity and SDK/resource checks still require native audits;
the annotation overlay alone is not an option-cell pass.

When comparing clustered targets against an older elaboration, check trace
ordering separately from compute and memory hardware. Trace ports enumerate
`traceNodes`; the current hierarchy uses tile-ID `SortedMap`s. An older
elaboration can enumerate those observers in a different order. Accept a trace
permutation only after proving a bijection over every original lane, matching
each payload with its original clock and reset, retaining every bridge and its
constructor parameters, and comparing all remaining hardware and annotations.
Record the exact changed connections and numeric trace-stream ordering in the
receipt. A permutation is not byte identity, and neither missing observers nor
independent clock/reset permutations qualify. Private module alpha-renames must
also preserve annotation targets and dedup groups; do not rewrite arbitrary
annotation strings or inline RTL to make a comparison pass.

`memory_activation.py` checks the memory implementation selected by a finished
native row:

```sh
python3 automation/config_matrix/memory_activation.py \
  --candidate path/to/row/candidate --memory FRFCFS16GBQuadRankBankedLLC4MB \
  --output path/to/memory-architecture.json
```

The checker currently handles targets with one FASED bridge, or explicitly no
FASED bridge. It traverses generated module instances from `FPGATop` and requires
the selected FCFS, FRFCFS or latency-pipe implementation to be reachable, checks
LLC presence and bank count, and checks the generated FASED driver register
selection. An unused matching module definition cannot satisfy these checks.
For targets without an original memory model, use `--not-applicable`; this
requires both the live FASED architecture and driver constructor to be absent.
The receipt pins the RTL, generated header and checker. This is a structural
activation check; DRAM timing, capacity behavior, native receipt integrity,
SDK compilation, external resources and full RTL consumers require their
separate checks.

For a full SDK metasim build with a Conda-provided Verilator and a system C++
compiler, set both make variables `CXX` and `LINK` to the system compiler.
Verilator's generated makefile configures them independently. Include the
environment's dependency-library directory in the linker search path and
runtime search path when those libraries come from Conda. Preserve the native
publication receipt and check the resulting executable, packaged C++ symbols
and generated emulator/driver symbols. Header probes and recipe expansion are
separate evidence from this full build and link; running a target workload is
another validation step.

Cloned tiles and board-specific host memory
-------------------------------------------

Rebuild the frontend after updating FireSim or TraceIO. Cloned tiles share
the prototype's register-file and FAME5 annotations. Each hart still has its
own trace and clock. For a 64-hart target, check all 64 connections in hart
order as well as the number of extracted TracerV bridges. The isolated
`clone_frontend.py` build uses the same sources as the generator. Run
`java -cp path/to/frontend.jar configmatrix.FireSimTraceOrderCheck` on that
build to exercise collection ordering for 1 through 128 harts.

For `MultiNoCConfig` on VCU118, the four FASED bridges together require more
host transaction ID bits than the interface exposes. Select
`--axis 'host_id_reuse=idbits=2,flight=7'` with the extended matrix runner,
or `--host-memory-id-reuse=2,7` with the native compiler. This preserves all
four target memory channels. The selection is specific to the tested profile
and does not change the board default.

For `FireSimCVA6Config` on VCU118 and Corigin, elaborate with target DRAM
reduced to 4 GiB and 8 GiB respectively. The compiler checks the cacheable
and executable sizes as a pair against the exact CVA6 source and interface.
Changing the FASED timing profile alone leaves the target address map intact.
