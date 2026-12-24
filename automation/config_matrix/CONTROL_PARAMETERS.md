Explicit compiler parameters
============================

`control_matrix.py` extends an immutable parent inventory with the finite
`control_address_bits` axis: platform default, 13, 16, and 32 bits. It preserves
the parent's targets and other axes, including host-memory ID reuse. These
values describe the source `midas.widgets.CtrlNastiKey` override
`up(CtrlNastiKey).copy(addrBits = N)`; data and ID widths retain their platform
values.

```sh
python3 automation/config_matrix/control_matrix.py inventory \
  --parent path/to/parent/inventory.json --output path/to/new-inventory

python3 automation/config_matrix/control_matrix.py run \
  --inventory path/to/new-inventory/inventory.json \
  --compiler path/to/frozen/goldengate-circt --output path/to/new-run \
  --target freechips.rocketchip.system.EightChannelConfig \
  --platform vcu118 --baseline --jobs 1 \
  --axis 'control_address_bits=ctrlbits=13' \
  --axis 'host_id_reuse=idbits=2,flight=7'
```

Logical matrix profiles retain both settings. Actual native commands pass
`--control-address-bits=13` and `--host-memory-id-reuse=2,7` separately from the
Scala platform profile. Execution receipts record both parameter values. Use
`control_address_bits=` to select the original platform default explicitly.
Library-system inventories continue to use their original library harness and
working directory through this companion.

The native control address option accepts widths from 3 through 63 and rejects
duplicates or invalid values before opening the target. Widget allocation must
still fit the chosen address space. The option does not infer a larger space
from a target's register count. In particular, original Vitis defaults to 12
bits and can legitimately reject designs with many TracerV or counter widgets;
an explicit wider source configuration must be selected for those designs.
Changing the width does not remove bridges or reduce the target's core count.

For `freechips.rocketchip.system.OctoChannelBenchmarkConfig` on Vitis, use
`--axis 'control_address_bits=ctrlbits=13'` for both
`FRFCFS64GBQuadRankLLC4MB` and `FRFCFS64GBQuadRankBankedLLC4MB` with
`WithSynthAsserts` and `WithMultiCycleRamModels`. Each of the nine FASED
models has 68 four-byte registers. Each bank rounds up to 512 bytes, so the
models alone take 4,608 bytes. The full control map needs 4,856 bytes.
The 12-bit default exposes only 4,096 bytes. Keep the width fixed at 13
bits across this cache comparison, including the generated AXI4-Lite
ports and control clock converter.

When the combined regions exceed the selected width, the allocator reports
the total rounded bytes and the minimum address width, if supported. Record
the wider setting as a separate matrix case. Keep the original failure as
evidence of the platform limit.

An inventory's planned row count is a declaration, not a test result. Native
compilation, actual SDK checks, source-hardware comparisons, and behavioral
tests have separate receipts. Numeric constructor values outside these finite
axis settings, other source parameters, and unattempted cells remain pending.
