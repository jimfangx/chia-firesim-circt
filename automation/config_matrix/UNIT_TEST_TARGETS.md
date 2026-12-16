Original standalone unit-test targets
=====================================

`unittest_matrix.py` inventories every Config declaration in
`freechips.rocketchip.unittest`, through the actual frontend class hierarchy.
The initial source inventory has eight named test configurations, eight
no-argument test selectors, and the argument-taking `WithTestDuration` fragment.
All declarations remain visible. A selector's constructor alone does not prove
that its required parameter values exist.

`reference/UnitTestFireSimHarness.scala` wraps the original
`chipyard.unittest.TestHarness`, which instantiates the original Rocket Chip
`UnitTestSuite`. The suite's start sequencing, complete test list, timeout
parameters, traffic, assertions, printf statements and completion reduction stay
unchanged. The wrapper exposes exactly original `io.success` through
GroundTestBridge, supplies the original single clock relationship through a
1:1 RationalClockBridge, and adds reset/peek-poke infrastructure. The original
harness has no absolute clock frequency. `RequireSyncReset` preserves its
original synchronous reset type when instantiated beneath the RawModule.

The isolated frontend adds only this wrapper. Recompiling the seven original
unit-test source files produced 61 classes byte-identical to the parent
frontend, including its Configs, original TestHarnesses, UnitTestSuite and
UnitTest code. The parent JAR and protected assembly remain unchanged.

```sh
python3 automation/config_matrix/unittest_frontend.py \
  --base path/to/existing/frontend.jar \
  --compile-command path/to/pinned/scalac-command.json \
  --output path/to/new-unit-wrapper
python3 automation/config_matrix/unittest_matrix.py inventory \
  --parent path/to/source-adapted/inventory.json \
  --frontend-receipt path/to/new-unit-wrapper/frontend-build.json \
  --output path/to/new-unit-inventory
python3 automation/config_matrix/unittest_matrix.py run \
  --inventory path/to/new-unit-inventory/inventory.json \
  --compiler path/to/frozen/goldengate-circt --output path/to/new-run \
  --target freechips.rocketchip.unittest.AMBAUnitTestConfig \
  --platform f2 --baseline --jobs 1
```

The compiler JSON contains the actual Java/scalac command, classpath and plugin
flags, followed by `-d` and sources. The builder replaces only the parent
classpath, isolated output directories and source list. A current-source byte
mismatch stops publication; it does not silently replace original test classes.

The runner retains each original Config recipe as a single class, uses the
source-specific top, and verifies the parent declaration pins plus its own
source, helper and original unit-test files. Parent target and fragment records
are retained separately in the new inventory. Platform, compiler-option and
explicit control/host-ID axes remain inherited; no target RAM, transactions or
source timeout multiplier is reduced to obtain a pass.

Paired elaborations compare all reachable original `TestHarness` definitions
and instances while removing source locations only. This source check is
separate from native compilation, SDK/resource closure, synthesized assertion
and print checks, and runtime execution. Selecting a compiler option alone
cannot prove that it exercised a nonempty feature. Parameter-incomplete
selectors and numeric fragment choices remain unresolved compositions rather
than becoming exclusions or silently receiving invented defaults.

The first paired elaboration audit attempted all 16 no-argument declarations
on both harnesses. Twelve complete compositions preserve every reachable
original harness definition. The other four selectors fail on the original
harness and the FireSim wrapper with the same missing `TestDurationMultiplier`
key. They remain explicit parameter-composition gaps. The eight named Configs
already retain their original duration choices, including multiplier 10 for
the four AMBA/TileLink suites; no smaller timeout or workload was supplied.

Additional standalone libraries
-------------------------------

`unit_library_inventory.py` discovers every public Config declaration in
`testchipip.test` and `radiance.unittest` from the same verified frontend. It
rechecks an isolated source-class audit against the actual JAR and preserves
both the prior standalone target records and the inherited Chipyard records.
The existing `unittest_matrix.py run` command accepts the resulting inventory;
its harness still instantiates the original UnitTestSuite without replacing
its tests or completion signal.

The first additional audit recompiles the three TestChip test source files and
Radiance's unit Config source. All 84 emitted classes match the tested frontend.
This is a freshness check for those files, not a claim that every dependency in
those libraries has been recompiled or that their host interfaces are supported.
The inventory retains 12 no-argument candidates and two parameterized fragments.
Each candidate requires paired original/FireSim elaboration and complete target
fidelity before native support can be credited.

ClockUtil tests retain their independent clock generators and real-time period
monitors. Radiance coalescing logger tests retain their original trace-file
stimulus. These need explicit clock/host-interface assessment. Radiance's
`TestDurationMultiplier` is a different parameter key from the Rocket Chip key.
The current synthesis-dummy source ignores its `nLanes` argument and constructs
`nMemLanes=4`; named lane variants must be tested as actually emitted, without
silently changing their hardware or claiming the names prove distinct sizes.

Assertion depth and option activation
------------------------------------

Large assertion payloads can form deep FIRRTL expression chains. Dependency
analysis uses explicit DFS frames for local electrical sources, an iterative
inline-expression walk preserving named-signal breadth-first order, and an
iterative static external-selection walk. The regression checks 20,000-level
inline expressions, named chains and a combinational cycle on the normal
process stack. The packed assertion vector, original messages and target
checks are retained; increasing the process stack is a diagnostic only.

A selected option does not prove a nonempty feature. Record the synthesized
assertion instances and print-bridge metadata separately from the profile
name. For example, the original unit-test printf selections currently have no
PrintBridge metadata and do not establish nonempty print synthesis coverage.

TestChip randomized elaboration workloads
----------------------------------------

`TLCTCTester` creates a new Scala `Random` instance and emits four 32-entry
traffic tables per tester. Independent original and wrapped elaborations can
therefore differ in their address, read/write and size literals. Setting the
shared Scala Random singleton's seed would not control these new instances.

`freeze_testchip_tables.py` preserves all 256 original table entries across the
two tester definitions in the audited recipes. It copies only the literal
values into a fresh adapted FIRRTL input and requires exact complete reachable
`TestHarness` fidelity before publishing it. Other constants, statements,
assertions, clocks and parameters remain checked. Unsupported layouts and
unrelated target changes fail instead of being normalized. The original
elaborations stay immutable.

`unit_library_run.py run` uses the existing unit-test runner and applies this
step after fresh Java elaboration, before blackbox snapshots and input hashing.
The workload inventory pins the original FIRRTL values and adapter sources so
different original random draws produce distinct input identities. Actual
source fidelity, native products, SDK compilation and RTL resources are still
verified separately. No original test class or traffic-generation algorithm
is replaced.

Opt-in success and ordinary-printf observers
-------------------------------------------

`unit_test_observers.py` adds annotations for the original TestHarness
`io.success` level, its unchanged clock/reset, and ordinary printf operations
retained by native CIRCT import. The counter measures success-high cycles
outside reset. No test traffic, timeout, constant, clock/reset or module
statement changes. Embedded CHIRRTL annotations and the sidecar are updated
together so the compiler can recognize their exact mirror.

The importer folds Chisel's assertion-diagnostic printf statements into
AssertOps. They remain original assertions and are exercised through
`WithSynthAsserts`; the observer selects actual PrintFOps instead of creating
references to statements that no longer exist. For ECC, 81 source printf
declarations import as nine ordinary prints and 72 assertions. The source
module definitions stay byte-identical.

```sh
python3 automation/config_matrix/unit_test_observers.py   --source path/to/original-firesim-elaboration   --output path/to/fresh-observer-input   --compiler path/to/frozen/import-compiler
python3 automation/config_matrix/unit_observer_run.py run   --inventory path/to/observer-inventory.json   --compiler path/to/frozen/compiler --output path/to/fresh-matrix   --target freechips.rocketchip.unittest.ECCUnitTestConfig   --platform f2 --baseline   --axis counter=WithAutoCounter --axis prints=WithPrintfSynthesis --jobs 1
```

The observer inventory admits 12 source-complete original Rocket unit recipes
and three Tensor/TestChip recipes. It retains all parent target records and
pending parameterized fragments. `unit_observer_run.py` first preserves any
original TestChip random tables, checks complete original harness fidelity,
then observes the source and snapshots resources. Executed import inputs,
original workload stages and observer receipts remain immutable, hashed input
products. A pre-observer fidelity receipt resolves its historical FIRRTL hash
through that immutable stage snapshot; a separate final comparison verifies
the actual annotated native input against the original harness.

Feature verification checks nonempty CSV event metadata, original print
formats, counter-printf formats, and assertion messages for every selected
mode. `WithAutoCounterPrintf` enables print synthesis as in the source Config,
even when the explicit printf selector is empty. Compiler profile names alone
do not establish activation. The observer-disabled ECC baseline also retains
byte-identical original final simulator RTL, SDK headers, constraints and
memory metadata. This optional observer variant is distinct from the original
unobserved baselines and does not relabel their coverage.
