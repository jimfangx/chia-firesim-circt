# Remaining 129 FireSim transform checks

Use [summary.json](summary.json) for counts, [results.csv](results.csv) for the 129 cases
and [coverage.csv](coverage.csv) for the cumulative six-board table. The original
[ledger](../run/ledger.jsonl) is immutable. Run `python3 report.py` here to refresh
the merged results. The script checks the original 129 gaps against the prior
matrix and verifies retry input receipts, compiler hashes, emitted products, memory
capacity and extracted widgets. Each target and board counts once. A passing
profile may use a modified target, such as reduced DRAM, a harness adapter or
a clock adjustment. Historical passes span compiler versions and include smoke
targets. These counts do not imply FPGA fit or execution.

## Repaired cases

| Index | Target | Board | Change |
|---|---|---|---|
| 32 | MultiNoC | VCU118 | Keep the four FASED instances and enable host ID reuse with `--host-memory-id-reuse=2,7`. |
| 75–80 | VexiiRiscv | All six | Run the generator via its compiled classpath using the original options and address regions. |
| 95–96 | FireSimCVA6 | Corigin, VCU118 | Recognize exactly matched 8 and 4 GiB CVA6 cacheable and executable apertures. |
| 127–128 | Native64MegaBoomFAME5Audit | Corigin, VCU118 | Apply annotations once per clone prototype. Preserve all 64 traces and clocks in hart order. |

The first two CVA6 retries used the patched compiler. Cases 32 and 128 use the
original pinned compiler with corrected settings or frontend inputs. Case 127
uses the patched compiler. The report accepts only the corrected Corigin result
under `ordered/test-127`. The earlier diagnostic `test-127` has unordered traces
and is deliberately excluded. The VCU118 input in `inputs` resolves to the
verified ordered input under `direct`. Ignore the unsuccessful sbt diagnostic
under `inputs/chipyard.VexiiRiscvConfig` when evaluating the offline run.

## Local reproduction

From this folder, use fresh output directories. `replay.py` defaults to all
11 cases and the isolated patched compiler. It uses the combined `frontend.jar`,
the batch's original adaptation classes, and the local Vexii generator classpath.
For example, run just the two CVA6 cases against the normal local build with

```sh
python3 replay.py /tmp/fsim-cva6-replay --indices 95 96 \
  --compiler /scratch/jfx/fsim-circt/.local/goldengate-circt-tests/goldengate-circt
```

Use `--elaborate-only` to regenerate just the inputs. `--prepared jar-check`
reuses the verified combined-frontend inputs. The packaged frontend replaces
the changed classes in the batch assembly. It is intended for the recipes
above. Keep using the original batch artifacts for historical reproduction.
The standard compiler replay is recorded in [rebuild.json](rebuild.json).
Run `python3 check_rebuild.py` to recheck the artifacts and compare emitted
SystemVerilog line by line after removing tab-delimited source comments.

For standalone local Vexii elaboration with the updated frontend, set

```sh
export VEXIIRISCV_GENERATOR_CLASSPATH="$(cat "$PWD/vex-build/classpath")"
```

The default sbt path could not resolve all dependencies offline. This classpath
uses the checked-out generator and SpinalHDL, compiled with cached Scala 2.13.16
instead of the stock Scala 2.12.18 build. The local helper scripts `offline.py`,
`port.py` and `names.py` record compatibility edits to staged copies, including
collection conversions, ordering and host utility changes. The generator still
emits RTL for the specified address map. The combined frontend regenerates the
identical Vexii Verilog used by the six tests. No equivalence to the stock sbt
build or Vexii CPU workload execution has been established.

## Additional checks

- [Crossbar reference comparison](idreuse/verification.json) exercises four
  models, two channels, two ID bits and a flight cap of seven. This is a
  component test of the option.
- The CVA6 probes in `cva4` and `cva8` check the exact emitted parameters,
  synthesis mode, and 6,000 target cycles of native FAME against the reference
  per size. The source regression `test/Analysis/CVA6MemoryRegionsTest.py`
  checks 4, 8 and 16 GiB matches, six cross-size mismatches and three changed
  sources using an elaborated FireSimCVA6Config input directory.
- The six input comparisons under `jar-check/inputs` check FIRRTL module bodies
  ignoring source locations, bridge and model annotation identities, and DRAM
  regions. The Vexii comparison also checks the blackbox RTL digest.
