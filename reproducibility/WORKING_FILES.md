# CIRCT working files, 24 December 2026

[working-files](working-files) mirrors selected files under the development
checkout's ignored `.local/` directory. It contains working scripts, probes,
adapters, batch plans, ledgers and results. Keep the historical paths and
file bytes when comparing them with hashes recorded in the run manifests.
The top-level `TESTED_CONFIGS.csv` is the earlier checkpoint.

## Where to start

* The [six-board summary][summary] counts 224 targets on each of six boards.
  The [table][coverage] counts a target and board once if any qualifying
  profile passed. Results span compiler revisions and include adapted targets
  and smoke tests. They do not establish coverage of every FireSim option,
  FPGA fit or workload correctness.
* The [last 129 cases][results] include eleven successful retries. The
  [repair notes][fixes] describe changes to memory, clocks, clone handling,
  external modules and offline elaboration.
* The [F2 table](working-files/f2-1223/f2-coverage.csv) distinguishes archived
  boots from the four [December 23 runs](working-files/f2-1223/queue-finished.json).
  Each design directory contains a build recipe selection and a workload
  receipt with the UART digest. [Cleanup](working-files/f2-1223/cleanup-verified.json)
  records release of the four jobs.

## Using the archive

The scripts are historical working copies. Some depend on absolute paths,
specific tool versions, local checkouts, generated inputs and earlier run
directories. The archive omits toolchains, credentials, build trees, JARs,
bitstreams, disk images and bulk simulator output. References to these local
artifacts in the original notes and ledgers require the corresponding files.
Some helpers write to the source tree or manage billable AWS resources.
Review paths and resource settings before running them.

For inspection in a fresh milestone checkout, restore the relative paths
from the repository root with the following commands. Keep existing runs
separate from this snapshot.

```sh
mkdir -p .local
cp -an reproducibility/working-files/. .local/
```

[summary]: working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/summary.json
[coverage]: working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/coverage.csv
[results]: working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/results.csv
[fixes]: working-files/config-matrix/diverse-sweep-20261123/followup-20261125/representative-two-days/next-batch-20261216-parity/remaining-129-20261222/fixes/README.md
