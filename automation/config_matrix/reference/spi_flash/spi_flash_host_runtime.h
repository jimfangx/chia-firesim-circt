#pragma once
#include "spi_flash_cycle_coordinator.h"
#include "source_flash.h"
#include <memory>

#ifndef SOURCE_FLASH_CAPACITY
#error Source-backed SPI model capacity must be supplied by its checked build
#endif
#ifndef SOURCE_FLASH_READONLY
#error Source-backed SPI model read-only parameter must be supplied by its checked build
#endif

struct spi_flash_host_config {
  const char *request, *response, *plusarg;
  uint64_t capacity;
  bool read_only;
};

// The current original Chipyard SPI configurations each have one spiflash0.
// Reject a parameter/library mismatch before touching the target. The generic
// cycle coordinator itself supports multiple independent endpoint callbacks.
class spi_flash_host_runtime {
  std::unique_ptr<source_flash> model;
  std::unique_ptr<spi_flash_cycle_coordinator> coordinator;
public:
  spi_flash_host_runtime(peek_poke_t &peek_poke,
                        const std::vector<std::string> &args,
                        const std::vector<spi_flash_host_config> &configs) {
    if (configs.size() != 1 || std::string(configs[0].plusarg) != "spiflash0" ||
        configs[0].capacity != uint64_t(SOURCE_FLASH_CAPACITY) ||
        configs[0].read_only != bool(SOURCE_FLASH_READONLY))
      throw std::invalid_argument("SPI flash metadata does not match compiled original source backend");
    std::vector<char *> argv;
    argv.reserve(args.size());
    for (auto &arg : args) argv.push_back(const_cast<char *>(arg.c_str()));
    model = std::make_unique<source_flash>(int(argv.size()), argv.data());
    // Execute original DPI image/size guards during initialization, including
    // a zero-cycle run. No target edge is issued by this source pin reset.
    model->exchange({false, true, true, 0, 0});
    coordinator = std::make_unique<spi_flash_cycle_coordinator>(peek_poke,
      std::vector<spi_flash_endpoint>{{configs[0].request, configs[0].response,
        [this](uint32_t p) {
          flash_request request{bool(p & 1), bool(p & 2), bool(p & 4),
            uint8_t((p >> 3) & 15), uint8_t((p >> 7) & 15)};
          return model->exchange(request).resolved;
        }}});
  }
  bool advance_one(const std::function<bool()> &service_bridges) {
    return coordinator->advance_one(service_bridges);
  }
  bool settle(const std::function<bool()> &service_bridges) {
    return coordinator->settle(service_bridges);
  }
  uint64_t completed_cycles() const { return coordinator->completed_cycles(); }
};
