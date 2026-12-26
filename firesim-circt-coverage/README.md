# FireSim CIRCT test cases and coverage

As of 23 December 2026, **224 targets had at least one successful Golden Gate
transform on each of six platforms** (1,344 of 1,344 target and platform
pairs). **Nine targets had a recorded Linux boot on F2**, including four
retested on 23 December.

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
   inventory][prior] already had a pass. The last three columns describe F2
   Linux runs separately. `untested` refers only to the 23 December batch.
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

All four [23 December runs][runs] booted Linux and powered off. Each target
cycle count matched its earlier reference. The [F2 history][f2] records 77
earlier passes and these four runs, for 81 passes across nine distinct targets.
The other 215 targets have no recorded F2 Linux pass in this dataset.

| Target retested on 23 December | Target cycles |
| --- | ---: |
| `chipyard.MegaBoomV3Config` | 2,778,604,292 |
| `chipyard.RocketConfig` | 29,285,607,122 |
| `chipyard.ShuttleConfig` | 7,541,925,932 |
| `firechip.chip.FireSimGENV256D128ShuttleConfig` | 4,101,749,192 |

The earlier-only passes were the instrumented, multiclock, single-NIC,
threaded quad-core and two-NIC FireSim CIRCT Rocket configurations.
The records do not establish hardware execution on the other five boards.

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
