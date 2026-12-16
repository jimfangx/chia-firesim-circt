HLS-generated targets
=====================

`chipyard.GCDHLSRocketConfig` retains its original Rocket core, TileLink MMIO
peripheral and subtraction-based `ap_uint<32>` GCD algorithm. Its original Scala
blackbox constructor runs the original resource Makefile and binds **both** the
vendor-generated top and pipeline helper with `BlackBoxPathAnno`.

`hls_environment.py` provides an isolated resource working directory. It maps
only the Makefile's original `vitis_hls run_hls.tcl` invocation to the installed
Vitis 2025.2 `vitis-run --mode hls --tcl run_hls.tcl`. It runs actual C synthesis;
it does not synthesize a replacement algorithm or build a bitstream. The
original U200 part and 10 ns HLS constraint remain unchanged. Generated generic
RTL can subsequently be compiled for each FireSim platform.

```sh
python3 automation/config_matrix/hls_environment.py prepare \
  --output path/to/new-hls-environment \
  --java .conda-env/lib/jvm/bin/java
python3 automation/config_matrix/hls_environment.py inventory \
  --parent path/to/source-adapted/inventory.json \
  --environment path/to/new-hls-environment/environment.json \
  --output path/to/new-hls-environment/inventory.json
python3 automation/config_matrix/chipyard_matrix.py run \
  --inventory path/to/new-hls-environment/inventory.json \
  --compiler path/to/frozen/goldengate-circt \
  --output path/to/new-results --target chipyard.GCDHLSRocketConfig \
  --platform f2 --baseline --jobs 1
```

The derived inventory retains every parent target and recipe. Its pinned Java
launcher sets only `user.dir` and the shim search path, so the original Scala
constructor writes into the isolated tree. It validates source inputs and
vendor-generated RTL before and after each invocation. A different source/tool
or generated result requires a new environment. Canonical source resources and
the parent frontend JAR remain untouched. Other generator resource paths are
exposed through symlinks; the utility writes only its isolated HLS outputs.

Native RTL emission must retain path sources before hierarchy inlining, just
like inline sources. One external module may own several source files. Resolve
relative input paths against the FIRRTL input directory, validate targets and
filename/content conflicts before attaching annotations, and let CIRCT emit
its standard resource list. Replaying the complete historical annotation archive
would incorrectly resolve unrelated obsolete targets.

`verify_blackboxes.py` checks source files bound to external definitions that
are actually instantiated in the emitted RTL. Each required top/helper must
appear once in `firrtl_black_box_resource_files.f`, with matching source bytes
except the single final LF removed by CIRCT's established blackbox exporter
and an optional exact compiler banner matching the native RTL's first line.
The audit records each formatting change and explicitly lists inactive source
annotations. Missing files, changes elsewhere in a file and duplicate/conflicting
resource entries fail. This complements SDK checks; a zero compiler return code
and valid C++ header do not prove that external RTL was exported.

Behavior checks remain separate: original C++ versus vendor RTL, source target
structure, and physical state/clock semantics under FAME stalls. A component
fixture with registered output sampling validates clock gating without claiming
an automatic direct combinational dependency contract for the HLS blackbox.
In particular, the original algorithm's `x=0,y>0` nontermination is preserved;
it is not silently repaired or replaced for this compiler validation task.
