# FireSim CIRCT gap tests, 18 December 2026

[matrix.csv](matrix.csv) maps each of the 183 rows in [the original gap list](../targeted/requested-gaps.csv) to one test. The 54 designs span six platforms. The [manifest](manifest.json) records the commands, input locations, compiler digest and frontend dependencies. Generation and preflight do not run the cases.

| Platform | Compile now | Check memory rejection | Compile after elaboration |
|---|---:|---:|---:|
| U200 | 9 | 0 | 16 |
| U250 | 4 | 0 | 14 |
| U280 | 9 | 0 | 16 |
| F2 | 9 | 0 | 16 |
| VCU118 | 8 | 21 | 16 |
| Corigin | 8 | 21 | 16 |

## What the results mean

* The first 47 cases use pinned FIRRTL and annotations. These cover 42 historical compiler gaps and five LargeSPIFlashROMRocketConfig cases with the read-only SPI host bridge. Ara uses the original-resource frontend. Profiles are latency pipe (23), FCFS (14) and FRFCFS (10). The same model is used across boards for each design. An audited pass requires successful compilation, complete output products and checks on the extracted FASED regions, selected memory model and applicable bridges. It establishes coverage for the tested profile. The historical default invocation may still behave differently.
* Each capacity test retains the original 16 GiB request. VCU118 offers 4 GiB and Corigin offers 8 GiB. The 41 earlier rejections and the Native64MegaBoomFAME5AuditConfig Corigin timeout are checked for the specific LoadMem capacity error. A timeout, another error or a successful compilation fails this check. A verified rejection never contributes to successful build counts.
* [frontends.csv](frontends.csv) lists 16 independent elaboration tests with their earlier diagnostics. They use the November 23 frontend on the original configurations, adding WithMinimalFireSimDesignTweaks to FireSimSmallSystemConfig for harness clock and reset support. A successful elaboration with observable target bridges enables dependent board tests with synthesized assertions. Failed elaboration or adaptation blocks those boards. The 14 designs with no prior success account for 84 conditional tests. The two tethered designs account for 10 more. Known issues include unsupported original PLL behavior and missing chiplet binders. Passing an adapted design does not establish fidelity to the original PLL.

## Commands

From this directory, use `python3 run.py` to check the manifest, pinned inputs and history. To run a stage, use one of the following commands.

```sh
python3 run.py --run --stage compile
python3 run.py --run --stage reject_capacity
python3 run.py --run --stage after_elaboration
```

`python3 run.py --run` runs all stages serially and resumes from run/ledger.jsonl. The runner caches each frontend outcome, skips finished indices, retains failure workspaces and removes successful compiler products after recording their hashes. A frontend or compiler change calls for a new manifest and run directory. Results cover compilation and artifact checks only.

The history scan compared named profiles and normalized settings with prior records and pending plans. The supplementary scan covered standalone JSON commands. See [scan.json](scan.json) and [standalone-audit.json](standalone-audit.json). Unrecorded commands cannot be checked.
