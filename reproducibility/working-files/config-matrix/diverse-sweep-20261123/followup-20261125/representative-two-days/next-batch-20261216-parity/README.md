# FireSim CIRCT platform comparison

708 planned compiler runs cover 69 targets and 147 groups. Each group uses identical FIRRTL and annotation hashes and FireSim settings on at least two boards. 44 groups span all ten. The first row index identifies the group in [matrix.csv](matrix.csv). The compiler and commands are pinned in [cases.jsonl](cases.jsonl).

## Priority checks

- Start with F2 and U250 probes of four Radiance configurations and FireSimLargeBoomSV39CospikeConfig. The November baseline failed during LowerTypes or top shell construction. The fresh profiles use latency pipe and synthesized assertions.
- Run 133 Vitis cases, including trace generators, multiple UARTs, chiplets and multi-channel memory. The 3 OctoChannel Vitis cases set 13 control address bits and check the AXI-Lite and clock converter widths.
- Use explicit host ID reuse in 12 VCU118 cases. Validate internal, indexed and physical IDs on read and write channels. The master IDs are indexed to two bits with a limit of seven outstanding requests per ID.
- Exercise FCFS, FRFCFS and latency pipe on every platform. The runner checks generated products, scheduler and LLC structure, driver maps and applicable debug labels. Matching groups support comparison of compiler success and audits. They do not prove functional equivalence.

The [history audit](dedup-audit.json) scanned 37,175 nonempty files. It found zero duplicate cases or pending overlaps. Independent [group checks](group-checks.json) include 10 earlier queue and replay files. 51 target names are new to the six December batch results.

The conservative serial estimate is 44.0 hours in a resumable 48-hour window. Missing board timings use U250 as a proxy. The five compiler probes use planning estimates of 1,000 seconds per Radiance run and 200 per Cospike run before allowances. The plan deliberately includes cases without prior successes.

## Historical evidence

Snapshot at 2026-12-16 22:03:31 UTC. The six December queues include multiple compiler revisions. Each original index counts once. Alternate settings include two Vitis width changes and two VCU118 ID reuse changes. [Coverage detail](coverage.json) separates replays, variants, capacity exclusions and pending work.

| Platform | Passed directly | Passed on replay | Changed settings | Target names with success | Next batch |
|---|---:|---:|---:|---:|---:|
| u200 | 1650 | 29 | 0 | 129 | 51 |
| u250 | 1646 | 32 | 0 | 129 | 113 |
| u280 | 1645 | 30 | 0 | 129 | 51 |
| vcu118 | 1584 | 24 | 2 | 120 | 57 |
| f2 | 1641 | 31 | 0 | 120 | 111 |
| f1 | 1644 | 31 | 0 | 129 | 51 |
| nitefury | 1599 | 15 | 0 | 113 | 44 |
| vitis | 334 | 20 | 2 | 97 | 133 |
| corigin | 1601 | 25 | 0 | 125 | 46 |
| v80 | 1637 | 29 | 0 | 129 | 51 |

The separate [source inventory](inventory-coverage.json) counts exact names from the November snapshot. It combines successful direct baseline and other archived row receipts with the representative queue and December results. Of 224 candidates, at least 204 have evidence on one or more boards, 169 on all six originally requested boards and 147 on all ten. This is a lower bound. Candidates still need eligibility review. Adapted configurations can differ by board.

Compiler coverage does not establish runtime behavior, timing closure or FPGA operation. Vitis does not support the SimpleNIC incoming host stream. Physical memory capacity also limits which targets fit.

## Cases by target

| Target | u200 | u250 | u280 | vcu118 | f2 | f1 | nitefury | vitis | corigin | v80 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| chipyard.BoomV3TraceGenConfig | – | 3 | – | – | 1 | – | – | 3 | – | – |
| chipyard.BoomV4TraceGenConfig | – | 1 | – | – | 3 | – | – | 3 | – | – |
| chipyard.ComputeChiplet1Config | 1 | 3 | 1 | 1 | 1 | 1 | 1 | 3 | 1 | 1 |
| chipyard.ComputeChiplet2Config | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.DualLargeBoomAndDualRocketConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.DualLargeBoomAndSingleRocketConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.GCDTLRocketConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.GENV128D128ShuttleConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.GENV512D128ShuttleConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.GENV512D256ShuttleConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.IOChipletConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.LLCChipletConfig | 1 | 2 | 1 | 1 | 1 | 1 | – | 2 | 1 | 1 |
| chipyard.LargeBoomV3Config | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.LeanGemminiPrintfRocketConfig | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 3 | 1 | 1 |
| chipyard.MINV128D64RocketConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.MINV64D64RocketConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.MMIORocketConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.MediumBoomV4Config | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.MempressRocketConfig | – | 3 | – | 3 | 3 | – | – | – | – | – |
| chipyard.MultiSimMultiLinkSymmetricChipletRocketConfig | – | 3 | – | – | 1 | – | – | 3 | – | – |
| chipyard.MultiSimSymmetricChipletRocketConfig | – | 1 | – | – | 3 | – | – | 3 | – | – |
| chipyard.MultiUART2RocketConfig | – | 3 | – | – | 1 | – | – | 3 | – | – |
| chipyard.NonBlockingTraceGenConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.NonBlockingTraceGenL2Config | – | 1 | – | – | 3 | – | – | 3 | – | – |
| chipyard.NonBlockingTraceGenL2RingConfig | – | 3 | – | – | 1 | – | – | 3 | – | – |
| chipyard.QuadChannelRocketConfig | – | 3 | – | 3 | 3 | – | – | – | – | – |
| chipyard.REFV128D128RocketConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.REFV256D256ShuttleConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.REFV512D256M128ShuttleConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.REFV512D256RocketConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.REFV512D512ShuttleConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.Radiance8B8WFP16ClusterConfig | – | 1 | – | – | 1 | – | – | – | – | – |
| chipyard.RadianceClusterSmem16KConfig | – | 1 | – | – | 1 | – | – | – | – | – |
| chipyard.RadianceClusterSynConfig | – | 1 | – | – | 1 | – | – | – | – | – |
| chipyard.RadianceFP16ClusterSynConfig | – | 1 | – | – | 1 | – | – | – | – | – |
| chipyard.ReRoCCManyGemminiConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SbusMeshNoCConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SbusRingNoCConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SharedNoCConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.Shuttle3WideConfig | 1 | 1 | 1 | 1 | 3 | 1 | 1 | 3 | 1 | 1 |
| chipyard.ShuttleConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SimBlockDeviceMegaBoomV3Config | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SmallBoomV3Config | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| chipyard.SmallBoomV4Config | – | 1 | – | – | 1 | – | – | 1 | – | – |
| chipyard.Sodor1StageConfig | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| chipyard.Sodor2StageConfig | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| chipyard.Sodor3StageConfig | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| chipyard.StreamingPassthroughRocketConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| chipyard.TraceGenConfig | – | 3 | – | – | 1 | – | – | 3 | – | – |
| chipyard.TripleChipletConfig | – | 1 | – | – | 3 | – | – | 3 | – | – |
| chipyard.UARTTSIRocketConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| firechip.chip.FireSimCIRCTInstrumentedRocketConfig | 1 | 3 | 1 | – | 1 | 1 | – | 3 | – | 1 |
| firechip.chip.FireSimCIRCTThreadedQuadRocketConfig | 1 | 1 | 1 | – | 3 | 1 | – | 3 | – | 1 |
| firechip.chip.FireSimLargeBoomSV39CospikeConfig | – | 1 | – | – | 1 | – | – | – | – | – |
| firechip.chip.FireSimLeanGemminiPrintfRocketConfig | 1 | 2 | 1 | – | 1 | 1 | – | 2 | – | 1 |
| firechip.chip.FireSimQuadRocketSbusRingNoCConfig | 1 | 2 | 1 | – | 1 | 1 | – | 2 | – | 1 |
| firechip.chip.FireSimREFV256D128RocketConfig | 1 | 1 | 1 | – | 2 | 1 | – | 2 | – | 1 |
| firechip.chip.FireSimRocket1GiBDRAMConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| firechip.chip.FireSimRocket4GiBDRAMConfig | 1 | 2 | 1 | 1 | 1 | 1 | – | 2 | 1 | 1 |
| firechip.chip.FireSimRocketMMIOOnly1GiBDRAMConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.ClusterConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.DefaultBConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.DefaultFPGAConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.DefaultRV32BConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.DualCoreConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.OctoChannelBenchmarkConfig | 1 | 3 | 1 | 3 | 3 | 1 | 1 | 3 | 1 | 1 |
| freechips.rocketchip.system.QuadChannelBenchmarkConfig | – | 3 | – | 3 | 3 | – | – | – | – | – |
| freechips.rocketchip.system.RoccExampleConfig | 1 | 1 | 1 | 1 | 2 | 1 | 1 | 2 | 1 | 1 |
| freechips.rocketchip.system.SingleChannelBenchmarkConfig | 1 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 1 | 1 |

A dash means no test scheduled for that combination. Run `python3 run_batch.py --check` for preflight and `python3 run_batch.py` to start or resume.
