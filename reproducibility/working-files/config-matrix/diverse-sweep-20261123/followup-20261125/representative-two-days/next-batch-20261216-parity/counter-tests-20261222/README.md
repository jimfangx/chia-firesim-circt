# FireSim counter and frontend tests, 22 December 2026

[The matrix](matrix.csv) contains 28 cases. [The manifest](manifest.json) records the commands and pinned inputs. The batch is prepared for serial execution. No compiler outcomes are implied by preflight.

## Counter tests

Indices 4 through 27 form 12 pairs. Each pair holds the board, memory model, FIRRTL, selected events and printf synthesis constant. The counter mode changes between CSV and printf. Each test checks the selected bridge, ten expected event labels, the generated products and the applicable memory model. Labels use the original signal references to disambiguate repeated cover names. These checks do not compare runtime counter values.

| Board | Designs |
|---|---|
| F2 | VirgoFlash and MultiSimSymmetricChipletRocket |
| U200 | RadianceClusterSyn and FireSimLargeBoomSV39Cospike |
| U250 | FireSimSmallSystem and V4096Ara2LaneShuttle |
| U280 | RadianceClusterSmem16K and MultiSimMultiLinkSymmetricChipletRocket |
| VCU118 | VirgoHopper and MultiSimLLCChipletRocket |
| Corigin | LargeSPIFlashROMRocket and Radiance4CFP16ClusterSyn |

The three MultiSim designs use the intended peer on each credited SerialTL link. They exercise the composed system. Standalone support for these ports remains unverified. The SPI design uses the existing read-only adapter.

## Four F2 probes

Indices 0 through 2 add a 500 MHz tile request to the adapted ChipLikeRocket and two tethered variants. This test frequency matches the observed bus frequency. The adapted harness uses passthrough clocks. These cases cannot establish original PLL operation or FPGA suitability of the Verilator CI variant. Index 3 directs VexiiRiscv's nested sbt launcher to writable local caches. Dependency availability remains unverified. Elaboration failures block the corresponding compiler test.

## Execution

From this directory, use `python3 run.py` for preflight and `python3 run.py --run` for the full batch. Optional stage filters are `--stage counter` and `--stage frontend`. The runner records outcomes in run/ledger.jsonl and skips terminal cases when resumed. Frontend results are cached, including failures.

Preflight verifies the manifest and input hashes, the embedded and sidecar annotations, and the unchanged FIRRTL hardware outside the annotation block. The historical scans covered 37,187 files of prior runs and plans and 19,804 supplementary JSON files with no recorded duplicate profiles. See [scan.json](scan.json) and [standalone-audit.json](standalone-audit.json).
