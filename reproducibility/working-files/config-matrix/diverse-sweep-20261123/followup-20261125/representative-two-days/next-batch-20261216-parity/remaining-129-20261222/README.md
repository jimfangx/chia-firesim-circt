# FireSim CIRCT tests for the remaining 129 design and board pairs

The [matrix](matrix.csv) assigns one test to each entry in the [December 22 gap list](../counter-tests-20261222/coverage/remaining.csv). The [manifest](manifest.json) pins the compiler, frontend, adapters, previous inputs and commands. The 54 [elaboration recipes](frontends.csv) are prerequisites for 114 tests and are excluded from the 129 count.

| Board | Clock and bridge checks | Frontend adaptations | Reduced target DRAM | Total |
|---|---:|---:|---:|---:|
| F2 | 0 | 12 | 0 | 12 |
| U200 | 3 | 12 | 0 | 15 |
| U250 | 3 | 12 | 0 | 15 |
| U280 | 3 | 12 | 0 | 15 |
| VCU118 | 3 | 12 | 21 | 36 |
| Corigin | 3 | 12 | 21 | 36 |

## Execution

From this directory, run `python3 run.py` for preflight or `python3 run.py --run` to launch serially. Stage filters are `--stage clock`, `--stage frontend` and `--stage memory`. The runner resumes from run/ledger.jsonl. It skips completed and blocked rows, caches frontend outcomes and retains unsuccessful compiler outputs. Use a fresh batch for revised inputs. The command `python3 test_plan.py` checks the manifest against the gap list and exercises resume, blocked rows and bridge detection with synthetic results.

## Interpretation

- Cases 0–14 use the existing F2-tested, 500 MHz clock adaptation and check UART, TracerV and either TSI or FASED before and after bridge extraction. The first two verify U250 tethered designs. These checks do not exercise the original PLL.
- Cases 15–86 share a single frontend attempt per design. The [Scala adapters](Adaptations.scala) adjust debug, SerialTL termination, NoC mappings, tile populations, Radiance cluster wiring or memory size. The standalone chiplet tests leave remote links inactive. The VexiiRiscv probe tries the local sbt 1.8.2 cache. Dependency or elaboration failures can still block all six boards for a given design.
- Cases 87–128 change the target DRAM request during elaboration to 4 GiB on VCU118 and 8 GiB on Corigin. They check the annotated FASED allocation against this exact size before invoking CIRCT. The timing models are FCFS8GBQuadRank and FRFCFS8GBQuadRank respectively. The original 16 GiB variants retain their verified capacity rejections.

Only audited compilations establish coverage of the specified variants. The [history scan](scan.json) and [supplementary audit](standalone-audit.json) check recorded recipes, including known equivalent Rocket names. They cannot rule out unrecorded invocations or all structurally equivalent circuits. The batch does not build bitstreams or run FPGA workloads.
