These adapters preserve the original `TLSPIFlash` hardware and its target
clocks. They replace its analog pad wrapper with a digital request/response
exchange carried by the existing PeekPoke controller. The host backend compiles
the original TestChipIP flash RTL and DPI memory implementation without edits.

Build an immutable frontend and inventory with:

```sh
python3 automation/config_matrix/spi_flash_frontend.py \
  --parent-inventory PATH_TO_CHIPYARD_INVENTORY \
  --output PATH_TO_NEW_FRONTEND_DIRECTORY
```

Run the resulting inventory with the existing `chipyard_matrix.py` runner. The
recipes cover `LargeSPIFlashROMRocketConfig`, `SmallSPIFlashRocketConfig`, and
`ManyPeripheralsRocketConfig`. Every other parent target is retained.

After elaboration and native compilation, build the source backend and an
isolated SDK with:

```sh
python3 automation/config_matrix/spi_flash_runtime.py \
  --elaboration PATH_TO_ELABORATION \
  --candidate PATH_TO_NATIVE_CANDIDATE \
  --source-contract PATH_TO_VERIFIED_ORIGINAL_FLASH_SOURCE_CONTRACT \
  --output PATH_TO_NEW_RUNTIME_DIRECTORY \
  --jobs 2 --build-f2-driver
```

The source contract is the `source_reference_verified` receipt produced by the
original SPI harness audit. It binds all five original flash resources and the
original capacity, read-only and image-plusarg parameters. In this workspace it
is available at `.local/config-matrix/spi-flash-originals-20261122/verification.json`.

The optional F2 flag links the normal driver using the real FireSim makefiles
and AWS SDK. It does not execute the binary, open an FPGA, or build a bitstream.
The generated SDK is a separate copy; active SDK checks and inventories keep
their original inputs.

The coordinator observes current-cycle SCK, CS, reset, output and output-enable
pins, evaluates the source model, publishes the resolved DQ response, and then
issues STEP=1. Other bridge drivers are serviced during waits and after every
step. Scheduler credits still determine profiling and maximum-cycle boundaries.
Chunk stepping with a stale flash response is invalid.

At profiling and normal final-cycle boundaries, `settle` evaluates the paused
pins and commits any source-side write caused by the last SCK transition. It
caches the next response without poking it or issuing STEP, so it grants no
extra target edge. An aborted in-flight step is not completed merely to flush.

The original required `+spiflash0=IMAGE` behavior is retained. Read-only short
images return zero beyond their file length and ignore writes. Writable images
must cover capacity, and writes persist through the original shared mapping.
Initialization executes the original image guards even for zero-cycle runs.

The current source factory supports one `spiflash0` with parameters matching its
compiled source backend. The coordinator accepts multiple callbacks, but mixed
source-backend instances are not yet provided by this factory. Whole-Rocket
software execution and remaining FireSim option combinations need their own
evidence; controller component tests and platform compilation do not establish
those results.
