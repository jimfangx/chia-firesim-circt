# FireSim CIRCT test plan for December 13

**1,258 planned cases** cover 41 targets and 393 target and platform combinations. The serial estimate is 44.0 hours with a resumable 48-hour window. Each estimate includes a 22% allowance over the slower of the recorded platform baseline and the median for that design, plus four seconds. These estimates can miss expensive debug transformations.

The compiler is pinned to the build with the FAME assertion and printf dependency fix. The first stage stresses external modules, clocks, bridges, and memory configurations. Later stages isolate individual changes and fill gaps in two- and three-option coverage.

## Execution order

| Stage | Case indexes | Cases | Serial hours |
|---|---|---:|---:|
| stress | 0–392 | 393 | 13.6 |
| single_change | 393–785 | 393 | 13.6 |
| scheduler_control | 786–973 | 188 | 7.0 |
| interaction | 974–1257 | 284 | 9.7 |

Read [matrix.csv](matrix.csv) for the full list. Each control references the stress case it changes in `compare_to`. The 188 scheduler controls hold DRAM size, ranks and LLC fixed. All ten LargeNVDLA platform runs have an assertion-off comparison. The NIC controls switch normal and loopback operation. Counter controls compare hardware counters with printf counters while keeping printf synthesis enabled.

## Cases by target and platform

| Target | u200 | u250 | u280 | vcu118 | f2 | f1 | nitefury | vitis | corigin | v80 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chipyard.AES256ECBRocketConfig | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 35 |
| chipyard.AsyncResetRocketConfig | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 37 |
| chipyard.BlockDeviceModelRocketConfig | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 37 |
| chipyard.BoomV4TraceGenConfig | 3 | 3 | 3 | 3 | 2 | 2 | 3 | – | 2 | 2 | 23 |
| chipyard.CVA6Config | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 4 | 36 |
| chipyard.CustomIOChipTopRocketConfig | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | 36 |
| chipyard.DMAV256D256RocketConfig | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | 36 |
| chipyard.DSPV256D128ShuttleConfig | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 37 |
| chipyard.DualSmallBoomV3Config | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 35 |
| chipyard.GCDExternallyClockedRocketConfig | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 36 |
| chipyard.GPIORocketConfig | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 37 |
| chipyard.LargeBoomAndRocketWithControlCoreConfig | 4 | 4 | 3 | 3 | 3 | 4 | 3 | 3 | 3 | 4 | 34 |
| chipyard.LargeNVDLARocketConfig | 3 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 36 |
| chipyard.LeanGemminiPrintfRocketConfig | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | 34 |
| chipyard.LoopbackNICLargeBoomV3Config | 3 | 4 | 3 | 3 | 4 | 4 | 3 | – | 3 | 4 | 31 |
| chipyard.LoopbackNICRocketConfig | 4 | 4 | 4 | 4 | 3 | 3 | 4 | – | 3 | 3 | 32 |
| chipyard.MMIOScratchpadOnlyRocketConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.ManyMMIOAcceleratorRocketConfig | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 37 |
| chipyard.MultiSimLLCChipletRocketConfig | 3 | 3 | 4 | 3 | 3 | 4 | – | 4 | 3 | 3 | 30 |
| chipyard.MultiSimMultiLinkSymmetricChipletRocketConfig | 4 | 4 | 4 | 4 | 4 | 3 | 3 | – | 4 | 3 | 33 |
| chipyard.MultiSimSymmetricChipletRocketConfig | 3 | 4 | 4 | 3 | 3 | 4 | 4 | – | 4 | 4 | 33 |
| chipyard.MulticlockRocketConfig | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | 34 |
| chipyard.NonBlockingTraceGenL2RingConfig | 3 | 3 | 2 | 2 | 3 | 3 | 3 | – | 3 | 3 | 25 |
| chipyard.RV32RocketConfig | 3 | 3 | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 36 |
| chipyard.ReRoCCTestConfig | 3 | 3 | 4 | 4 | 3 | 3 | 4 | 4 | 4 | 4 | 36 |
| chipyard.SV48RocketConfig | 4 | 3 | 3 | 4 | 3 | 3 | 4 | 4 | 3 | 3 | 34 |
| chipyard.ScratchpadOnlyRocketConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 2 | 2 | 28 |
| chipyard.ZstdCompressorRocketConfig | 4 | 4 | 4 | 4 | 4 | 3 | 3 | 4 | 3 | 3 | 36 |
| firechip.chip.FireSimCIRCTInstrumentedRocketConfig | 3 | 4 | 3 | – | 3 | 3 | – | 4 | – | 3 | 23 |
| firechip.chip.FireSimCIRCTThreadedQuadRocketConfig | 3 | 4 | 4 | – | 4 | 4 | – | 4 | – | 3 | 26 |
| firechip.chip.FireSimLeanGemminiPrintfRocketConfig | 3 | 4 | 3 | – | 3 | 4 | – | 4 | – | 3 | 24 |
| firechip.chip.FireSimNoMemPortConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| freechips.rocketchip.system.CloneTileConfig | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 2 | 2 | 3 | 26 |
| freechips.rocketchip.system.DefaultBufferlessConfig | 2 | 2 | 3 | 3 | 2 | 2 | 3 | 3 | 3 | 3 | 26 |
| freechips.rocketchip.system.DualBankConfig | 3 | 2 | 2 | 3 | 2 | 2 | 3 | 3 | 2 | 2 | 24 |
| freechips.rocketchip.system.DualChannelDualBankConfig | 3 | 3 | 3 | 3 | 3 | 2 | 2 | 3 | 2 | 2 | 26 |
| freechips.rocketchip.system.HeterogeneousTileExampleConfig | 3 | 3 | 2 | 2 | 3 | 3 | 3 | 3 | 3 | 2 | 27 |
| freechips.rocketchip.system.QuadChannelBenchmarkConfig | 2 | 3 | 2 | – | 2 | 3 | 3 | 2 | 2 | 3 | 22 |
| freechips.rocketchip.unittest.AMBAUnitTestConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| freechips.rocketchip.unittest.TLWidthUnitTestConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| freechips.rocketchip.unittest.TLXbarUnitTestConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| **Total** | 131 | 136 | 130 | 118 | 130 | 132 | 121 | 117 | 117 | 126 | **1258** |

A dash marks a missing successful baseline for that target and board in the selected inventory or an input above host capacity. The 17 gaps are listed in [summary.json](summary.json). Their eligibility is not inferred from this plan. ChipLikeClockingRocket shared inputs with the excluded RocketConfig. No selected input had ILA probes, so depth settings were omitted.

## Validation and scope

The planner excludes earlier successes, failures, and pending batch recipes. It checks identical FIR and annotation hashes across target names, normalizes aliases and implicit printf activation, and ignores settings for absent features. The [deduplication audit](dedup-audit.json) records the scan. [cases.jsonl](cases.jsonl) pins per-case inputs, commands, compiler digest, and expected bridge and memory details.

The runner checks generated products and FASED regions, the reachable memory scheduler and driver map when requested, selected counter labels, BlockDev and NIC collateral, and the Vitis shim where applicable. It records debug widget counts. It does not verify runtime timing, FPGA behavior, or equivalence to the Scala implementation.

From this directory, `python3 run_batch.py --check` validates the pinned plan. Running `python3 run_batch.py` starts or resumes the compiler cases. The append-only ledger goes to `run/ledger.jsonl`.
