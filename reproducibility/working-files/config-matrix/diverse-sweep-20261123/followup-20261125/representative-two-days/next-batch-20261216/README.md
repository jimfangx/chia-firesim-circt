# FireSim CIRCT test plan for December 16

**1,361 planned cases** cover 59 targets and 562 target and platform combinations. The serial estimate is 44.0 hours with a resumable 48-hour window. Each estimate includes a 22% allowance over the slower of the recorded platform baseline and the median for that design, plus four seconds. These estimates can miss expensive debug transformations.

The batch uses the compiler that passed the December 13 failure replays after fixes to AutoCounter child outputs and thread inlining with DontTouch. Of the 59 target names, 55 are new to the 8 earlier queue manifests. Four return for new counter and threading combinations. Earlier baseline compilations exist for every selected target and board pair.

The new targets include TripleChiplet, ClusteredRocket, QuadRocketSbusRingNoC, OctoChannelBenchmark with nine FASED models, and ten Constellation network tests. Every board exercises FCFS, FRFCFS and latency-pipe memory models.

## Execution order

| Stage | Case indexes | Cases | Serial hours |
|---|---|---:|---:|
| stress | 0–561 | 562 | 16.2 |
| counter_thread_control | 562–716 | 155 | 6.5 |
| llc_control | 717–1104 | 388 | 13.9 |
| single_change | 1105–1359 | 255 | 7.3 |
| interaction | 1360–1360 | 1 | 0.0 |

Read [matrix.csv](matrix.csv) for the full list. The `compare_to` column points to a case with the same input and platform. Only the setting in `changed_axis` differs.

- Each of the 31 counter groups contains six cases. Four switch CSV counters and model threading independently with print synthesis off. Two compare CSV and printf counters with print synthesis and threading on.
- 333 comparisons toggle the 4 MB last-level cache. Another 55 switch between banked and unbanked caches of the same size. The timing model and DRAM geometry stay fixed.
- 255 additional comparisons isolate assertion synthesis, RAM modeling or threading. The last case adds a previously uncovered interaction on Sodor.

## Cases by target and platform

| Target | u200 | u250 | u280 | vcu118 | f2 | f1 | nitefury | vitis | corigin | v80 | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chipyard.BoomV3TraceGenConfig | 2 | 2 | 2 | 2 | 3 | 3 | 2 | – | 2 | 2 | 20 |
| chipyard.BroadcastCoherenceRocketConfig | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 22 |
| chipyard.ClusteredRocketConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.DSPV512D128ShuttleConfig | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 22 |
| chipyard.DualRocketConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.DualSmallBoomV4Config | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.FFTRocketConfig | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 22 |
| chipyard.FPGemminiRocketConfig | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 22 |
| chipyard.GENV1024D128ShuttleConfig | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 22 |
| chipyard.GemminiShuttleConfig | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 22 |
| chipyard.I2CRocketConfig | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 22 |
| chipyard.L1ScratchpadRocketConfig | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 2 | 2 | 22 |
| chipyard.LargeBoomAndRocketConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.LeanGemminiPrintfRocketConfig | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 7 | 70 |
| chipyard.MINV256D64RocketConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 22 |
| chipyard.MbusScratchpadOnlyRocketConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| chipyard.MemtraceCoreConfig | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 2 | 2 | 22 |
| chipyard.MultiTSI2RocketConfig | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 22 |
| chipyard.MultiUART2RocketConfig | 2 | 2 | 3 | 3 | 2 | 2 | 2 | – | 2 | 2 | 20 |
| chipyard.NoCoresConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 3 | 2 | 22 |
| chipyard.NonBlockingTraceGenL2Config | 3 | 3 | 2 | 2 | 2 | 2 | 2 | – | 2 | 2 | 20 |
| chipyard.PrefetchingRocketConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 21 |
| chipyard.QuadRocketSbusRingNoCConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 3 | 30 |
| chipyard.REFV256D128M64RocketConfig | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 21 |
| chipyard.RadianceEmulatorConfig | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 21 |
| chipyard.RadianceFuzzerConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 21 |
| chipyard.SbusBypassRocketConfig | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 21 |
| chipyard.SbusScratchpadRocketConfig | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 21 |
| chipyard.Sodor3StageSinglePortConfig | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 21 |
| chipyard.SodorUCodeConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| chipyard.StreamingFIRRocketConfig | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 21 |
| chipyard.TinyRocketConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| chipyard.TraceGenConfig | 2 | 2 | 3 | 3 | 2 | 2 | 2 | – | 2 | 2 | 20 |
| chipyard.TripleChipletConfig | 3 | 3 | 3 | 3 | 3 | 3 | 3 | – | 3 | 3 | 27 |
| constellation.test.AXI4TestConfig01 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.AXI4TestConfig03 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.EvalTestConfig03 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.EvalTestConfig04 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TLTestConfigBiRingCL | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TLTestConfigBypassGD | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TLTestConfigCrossbarGD | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TLTestConfigMeshGD | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TestConfigBypassCL | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| constellation.test.TestConfigUniRingGD | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| firechip.chip.FireSimCIRCTInstrumentedRocketConfig | 7 | 7 | 7 | – | 7 | 7 | – | 7 | – | 7 | 49 |
| firechip.chip.FireSimCIRCTThreadedQuadRocketConfig | 7 | 7 | 7 | – | 7 | 7 | – | 7 | – | 7 | 49 |
| firechip.chip.FireSimCVA6Config | 2 | 2 | 2 | – | 2 | 3 | – | 2 | – | 2 | 15 |
| firechip.chip.FireSimDmiRocketConfig | 2 | 2 | 2 | – | 2 | 2 | – | 2 | – | 2 | 14 |
| firechip.chip.FireSimLeanGemminiPrintfRocketConfig | 7 | 7 | 7 | – | 7 | 7 | – | 7 | – | 7 | 49 |
| firechip.chip.FireSimRocketMMIOOnly4GiBDRAMConfig | 2 | 3 | 2 | 2 | 2 | 2 | – | 2 | 2 | 2 | 19 |
| freechips.rocketchip.system.DefaultFP16Config | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 21 |
| freechips.rocketchip.system.DualChannelBenchmarkConfig | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 21 |
| freechips.rocketchip.system.HypervisorConfig | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 2 | 2 | 2 | 21 |
| freechips.rocketchip.system.MemPortOnlyConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 21 |
| freechips.rocketchip.system.OctoChannelBenchmarkConfig | 3 | 2 | 2 | – | 2 | 2 | 2 | 2 | 2 | 2 | 19 |
| freechips.rocketchip.unittest.ECCUnitTestConfig | 1 | 1 | 1 | 1 | – | 1 | 1 | – | 1 | 1 | 8 |
| freechips.rocketchip.unittest.PLRUUnitTestConfig | 1 | 1 | 1 | 1 | – | 1 | 1 | – | 1 | 1 | 8 |
| freechips.rocketchip.unittest.PowerQueueTestConfig | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 20 |
| freechips.rocketchip.unittest.ScatterGatherTestConfig | 1 | 1 | 1 | 1 | – | 1 | 1 | – | 1 | 1 | 8 |
| **Total** | 148 | 146 | 145 | 120 | 144 | 145 | 117 | 132 | 119 | 145 | **1361** |

The [summary](summary.json) lists 28 omitted combinations. For 22, the inventory lacks a successful baseline within host memory capacity. For six, the available settings were already tested. The selected inputs have no ILA probes or NIC widgets, so ILA depth and NIC modes are outside this batch.

## Validation and scope

The [deduplication audit](dedup-audit.json) scanned 37,166 files and recorded three empty files separately. It found no duplicate recipes, pending overlaps or parse errors. The scan includes historical failures, normalizes aliases and implicit printf activation, and ignores settings for absent features. It also checks identical FIR and annotation hashes across target names. The [comparison checks](comparison-checks.json) list the prior queues and the returning targets.

[cases.jsonl](cases.jsonl) pins per-case inputs, commands, compiler digest, and expected bridge and memory details.

The runner checks generated products and FASED regions, the reachable memory scheduler, LLC bank structure and driver map when requested, selected counter labels, BlockDev collateral, and the Vitis shim where applicable. It records debug widget counts. It does not verify runtime timing, FPGA behavior, or equivalence to the Scala implementation.

From this directory, `python3 verify_plan.py` checks matched groups and past queues. The command `python3 run_batch.py --check` validates the pinned plan. Running `python3 run_batch.py` starts or resumes the compiler cases. The append-only ledger goes to `run/ledger.jsonl`.
