# Targeted CIRCT runs, 17 December 2026

[tests.csv](tests.csv) lists the 61 selected recipes in execution order and a prior baseline source for each. Source paths are relative to the workspace's .local/config-matrix directory. A baseline attempt may have failed. The other 647 entries from the 708-case parity plan remain deferred.

- 54 cases cover 48 targets for which only default settings appeared in the history. Some of these targets are tested on two platforms.
- 7 cases cover 7 more targets that had nondefault settings elsewhere but only default settings on the selected platform.

These classifications describe coverage before this launch. They use the captured run and plan history, normalized for aliases and target capabilities. A new combination can use individual features tested on other designs. The search cannot rule out unlogged commands.

The runner checks the original selection.json and matrix.csv hashes. Those launch files reflect the primary scan only. The supplemental scan found earlier ClusterConfig baseline receipts for F2 and Vitis in library-cluster-investigation-20261120/repaired-results.json. The two entries labeled unseen_board in matrix.csv therefore add new settings on previously attempted platforms. Both include LBP32R32W, synthesized assertions and multicycle RAM. No selected recipe matched a supplemental receipt.

From the parent directory, run `python3 targeted_report.py` to reproduce tests.csv from the saved history and standalone-audit.json. Use run/ledger.jsonl for status, filtering terminal events by the indices in selection.json. The launch.log file provides a short summary as each test finishes. The targeted runner shares the parent ledger so later runs can skip completed indices.

An audited result means the compiler and artifact checks passed. These tests do not cover Vivado implementation or FPGA runtime behavior.
