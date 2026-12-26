# FireSim CIRCT test cases and coverage

As of 23 December 2026, **224 targets had at least one successful Golden Gate
transform on each of six platforms** (1,344 of 1,344 target and platform
pairs). **Nine of the 224 targets ran on physical AWS F2 hardware**.
The [hardware ledger](fpga-runs.csv) records 93 observed executions, including
81 successful Linux boots and five successful bare-metal runs. One of the 81
boots failed a separate counter check.

This is cumulative evidence from the [port milestone][snapshot] across compiler
revisions. The tests used adapted harnesses, reduced memory sizes and smoke
targets such as `EmptyChipTopConfig`. A successful transform establishes that
one tested profile produced the required compiler outputs. It does not establish
that every option combination works, that the original unmodified target fits,
or that a bitstream meets timing. The entire matrix has not been rerun on the
[upstream compiler revision][compiler].

## Look up a test

1. Find the fully qualified target in [targets.csv](targets.csv). Each board
   column identifies a passing transform. `prior` means the [17 December
   inventory][prior] already had a pass. Filter `fpga_execution` to `f2` for
   hardware-tested targets. `no_record` means no execution evidence was found.
   The `f2_dec23_linux` column refers only to the 23 December batch.
2. For a value such as `remaining-32`, filter [cases.csv](cases.csv) to
   `batch=remaining` and `index=32`. This row shows the VCU118 profile for
   `chipyard.MultiNoCConfig`, the initial failure and the host ID reuse setting
   that passed. The batch and index together identify a case.
3. For older attempts, download the [historical case log][history]. Its 54,521
   rows include settings, variants, outcomes, source records and replay
   evidence when available. It covers a broader inventory, with repeated
   attempts and overlapping audits. Adding its row count to the later batches
   would double-count tests.

## Platform and feature coverage

The [December feature summary][features] counts successful cases per board.
Multiple settings on one target contribute multiple cases. The profile count
groups settings across targets and excludes NIC mode.

| Platform | Targets with a pass | December passing cases | Profiles excluding NIC mode |
| --- | ---: | ---: | ---: |
| Alveo U200 | 224 | 1,720 | 1,112 |
| Alveo U250 | 224 | 1,715 | 1,102 |
| Alveo U280 | 224 | 1,713 | 1,116 |
| VCU118 | 224 | 1,671 | 1,091 |
| Corigine Mimic Turbo GT (`corigin`) | 224 | 1,683 | 1,095 |
| AWS F2 | 224 | 1,715 | 1,131 |

The sweeps varied FCFS, FRFCFS and latency-pipe memory models, LLC and banked
LLC configurations, AutoCounter disabled, CSV and printf modes, synthesized
assertions and prints, multicycle RAMs, model multithreading, ILA depth and
normal or loopback NIC settings. The [NIC coverage gaps][nic] list untested
pairs of settings. The [earlier batches][earlier] also exercised F1, Nitefury,
V80 and Vitis. Those four platforms are outside the six-board denominator.

## Earlier December sweeps

The six run ledgers contain **15,308 cases** across ten platforms. Each
batch counts the last terminal entry per case index. Case 0 on 3 December
failed and then passed in the same ledger. The historical case log covers
only part of the 16 December batch.

| Batch ledger | Cases attempted | Audited in ledger | Failed in ledger |
| --- | ---: | ---: | ---: |
| [3 December][dec03] | 2,485 | 2,474 | 11 |
| [6 December][dec06] | 4,322 | 4,320 | 2 |
| [9 December][dec09] | 4,513 | 4,512 | 1 |
| [12 December][dec12] | 1,369 | 1,254 | 115 |
| [13 December][dec13] | 1,258 | 1,108 | 150 |
| [16 December][dec16] | 1,361 | 1,359 | 2 |

The [follow-up audit][earlier] classified the 281 failures as 266 successful
replays, four passes with changed settings and 11 capacity limits. It also
includes the 61 targeted cases below. A successful variant leaves the
original hardware request unverified.

## Cases attempted during the follow-up

The [case index](cases.csv) contains 401 cases across four batches. An
`audited` case passed compilation and the batch's output checks. A `blocked`
case stopped during elaboration. A `capacity_rejection_verified` case correctly
rejected an oversized request and earns no transform pass. The index keeps
each batch's own outcome even when a later batch succeeded.

| Batch | Cases | Recorded outcome |
| --- | ---: | --- |
| [targeted][targeted] | 61 | All 61 selected profiles passed across 55 targets. The other 647 entries in the 708-case plan were deferred. |
| [gaps][gaps] | 183 | 53 passed, 42 produced the expected capacity rejection and 88 were blocked at elaboration. |
| [counters][counters] | 28 | All 24 counter cases and three F2 clock probes passed. VexiiRiscv was blocked at elaboration. |
| [remaining][remaining] | 129 | 118 passed initially, eight were blocked and three failed in the compiler. All 11 corrected cases passed on retry. |

The counter tests compared 12 CSV and printf pairs, two pairs per board.
They checked bridge selection and ten event labels per case. Runtime counter
values were outside the test. The archive retains an [invalid invocation
attempt][invalid] separately. The index uses the corrected runner's ledger.

### How the final 129 pairs were covered

* **72 frontend cases** covered 12 designs on six boards. Adaptations included
  JTAG, SerialTL termination, NoC mappings, cluster wiring and tile population.
  Inactive remote links leave peer communication untested in standalone cases.
* **42 memory cases** reduced 16 GiB requests to 4 GiB on VCU118 and 8 GiB on
  Corigine. The original 16 GiB requests still exceed capacity.
* **15 clock and harness cases** applied a 500 MHz tile request to 13 pairs
  that lacked a pass outside F2 for the adapted clock, and rechecked two
  U250 tethered harnesses. The checks required UART, TracerV and TSI or FASED
  bridges. The original PLL remains unverified.

The [final results][results] record the compiler and RTL hashes alongside the
initial status and [retry details][repairs].

| Case indices in `remaining` | Target | What changed |
| --- | --- | --- |
| 32 | MultiNoC | Preserved four FASED models on VCU118 with `--host-memory-id-reuse=2,7`. |
| 75–80 | VexiiRiscv | Used a precompiled generator with local Scala compatibility edits on all six boards. Equivalence to the stock sbt build remains unverified. |
| 95–96 | FireSimCVA6 | Matched the cacheable and executable memory regions for 8 GiB on Corigine and 4 GiB on VCU118. |
| 127–128 | Native64MegaBoomFAME5Audit | Annotated clone prototypes once and checked all 64 trace and clock connections in hart order. |

## F2 execution

The 26 December audit identified **93 runs on 88 distinct AWS FPGA images**
between 22 October and 23 December. All nine targets below have at least one
passing Linux run. The other 215 targets have no verified FPGA execution
in the records reviewed. No hardware execution was found for U200, U250,
U280, VCU118 or Corigine. None of the 401 follow-up cases in
[cases.csv](cases.csv) matches an observed hardware run on both target and
platform. The board columns track compiler coverage only.

| Target | Observed runs | Linux passes | Bare-metal passes | Run failures | Feature checks passed |
| --- | ---: | ---: | ---: | ---: | ---: |
| `chipyard.MegaBoomV3Config` | 17 | 16 | 1 | 0 | — |
| `chipyard.RocketConfig` | 19 | 16 | 2 | 1 | — |
| `chipyard.ShuttleConfig` | 17 | 16 | 1 | 0 | — |
| `firechip.chip.FireSimCIRCTInstrumentedRocketConfig` | 3 | 2 | 0 | 1 | 2 |
| `firechip.chip.FireSimCIRCTMulticlockRocketConfig` | 4 | 3 | 0 | 1 | 2 |
| `firechip.chip.FireSimCIRCTNICRocketConfig` | 8 | 6 | 0 | 2 | 6 |
| `firechip.chip.FireSimCIRCTThreadedQuadRocketConfig` | 3 | 2 | 0 | 1 | 2 |
| `firechip.chip.FireSimCIRCTTwoNICRocketConfig` | 5 | 4 | 0 | 1 | 4 |
| `firechip.chip.FireSimGENV256D128ShuttleConfig` | 17 | 16 | 1 | 0 | — |
| **Total** | 93 | 81 | 5 | 7 | 16 |

The Linux, bare-metal and failure columns partition the observed runs.
Feature checks overlap Linux runs. A dash means no separate feature checker
was used. **85 runs passed all recorded runtime checks**. The 5 November
multiclock run at 04:18 UTC booted Linux and powered off cleanly, but its
counter accumulation/reset check failed. Two later multiclock runs passed
the feature check.

### Workloads and outcomes

* **Bare metal.** Five runs on 22 October executed the [checksum program][bare].
  It exercises stores, loads, arithmetic, UART and exit. All five produced
  `0x4d81038d93425513`. The shared program prints `CIRCT_METASIM_BARE` even
  when run on F2. The manager configuration and F2 driver identify the hardware.
* **Linux.** The [earlier history][f2] contains 77 passes before 23 December.
  The four [23 December retests][runs] booted Linux, powered off and matched
  earlier target cycle counts. See `f2_dec23_cycles` in [targets.csv](targets.csv).
* **Feature workloads.** The [runtime checkers][checks] verified AutoCounter
  samples and ordered printf output for single and multiple clock domains,
  four pinned software threads, and NIC traffic. The NIC cases checked 128
  packets per widget in normal, compile-time loopback, dual normal and mixed
  normal/runtime-loopback modes. All seven feature cases passed at least once.
* **Seven unsuccessful runs.** One Rocket boot timed out. Three runs failed
  while flushing printf data after poweroff. Two single-NIC runs stopped
  during boot with a token write mismatch or simulator error. One two-NIC
  guest reported a packet join failure despite a successful simulator exit.

| Target retested on 23 December | Target cycles |
| --- | ---: |
| `chipyard.MegaBoomV3Config` | 2,778,604,292 |
| `chipyard.RocketConfig` | 29,285,607,122 |
| `chipyard.ShuttleConfig` | 7,541,925,932 |
| `firechip.chip.FireSimGENV256D128ShuttleConfig` | 4,101,749,192 |

### Evidence and counting rules

[fpga-runs.csv](fpga-runs.csv) lists 104 FireSim manager invocations. Filter
`execution` to `observed` to select the 93 hardware runs. Seven `launch_only`
entries have a launch command without matching guest output. Four
`no_launch` entries stopped before launch. For those 11 entries the target
identifies the intended job and there is no execution credit.

| Evidence source | Manager invocations | Observed runs | Launch only | No launch |
| --- | ---: | ---: | ---: | ---: |
| `workspace` — main checkout and its background jobs | 78 | 77 | 0 | 1 |
| `integration_archive` — separate checkout referenced by the earlier F2 audit | 26 | 16 | 7 | 3 |

The `runtime_result` column combines the guest and feature results. A failed
feature check makes the overall run fail even if Linux powered off cleanly.

Each observed run has a manager log with metasimulation disabled, an FPGA
slot launch, a matching job and AGFI, a hardware summary with an F2 deployment
configuration, and a FireSim F2 UART transcript showing guest activity.
Duplicate transcripts from copies of the same job count once. A build receipt,
ready image, local simulation or standalone checker fixture is insufficient.

A Linux pass requires guest boot and poweroff markers, kernel power-down,
a simulator pass, positive target cycles and a clean driver exit. An explicit
guest failure overrides simulator success. The separate `feature_check`
column records the runtime checker outcome. `incomplete` means that the
run failed before the checker completed. A blank cycle count means that
the driver did not report a total.

The ledger includes the UTC manager start time, workload, hardware recipe,
deployed configuration, image ID and SHA-256 digests of the retained evidence.
For a failed checker, the checker digest identifies its error log. Raw manager
logs and UART transcripts remain in the run archives.

[snapshot]: https://github.com/jimfangx/chia-firesim-circt/tree/c62bb25b0fface4bad81522e233b4595719395aa
[compiler]: https://github.com/jimfangx/chia-firesim-submodule-circt/commit/26de82ecc833300c23b373f49e76a975d2ea1717
[prior]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/targeted/candidate-platforms.csv
[history]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/TESTED_CONFIGS.csv
[features]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/december-feature-coverage.csv
[nic]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/december-nic-pair-gaps.csv
[earlier]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/targeted/cumulative.json
[targeted]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/run/ledger.jsonl
[gaps]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/gap-tests-20261218/run/ledger.jsonl
[counters]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/counter-tests-20261222/run/ledger.jsonl
[remaining]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/run/ledger.jsonl
[invalid]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/counter-tests-20261222/invalid-invocations/ledger.jsonl
[results]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/results.csv
[repairs]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/README.md
[runs]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/f2-1223/queue-finished.json
[f2]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/f2-1223/f2-coverage.csv
[dec03]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261203/run/ledger.jsonl
[dec06]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261206/run/ledger.jsonl
[dec09]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261209/run/ledger.jsonl
[dec12]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261212/run/ledger.jsonl
[dec13]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261213/run/ledger.jsonl
[dec16]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/reproducibility/working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216/run/ledger.jsonl
[bare]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/automation/chia_firesim_circt/workloads/circt-metasim-bare/circt-metasim-bare.c
[checks]: https://github.com/jimfangx/chia-firesim-circt/blob/c62bb25b0fface4bad81522e233b4595719395aa/automation/chia_firesim_circt/feature_workloads/runtime_coverage.md
