#pragma once
#include "bridges/peek_poke.h"
#include <functional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

struct spi_flash_endpoint {
  std::string request, response;
  // The source backend owns all serial protocol, reset, edge, pad-resolution
  // and file-memory semantics. The coordinator supplies current-cycle pins.
  std::function<uint32_t(uint32_t)> exchange;
};

class spi_flash_cycle_coordinator {
  peek_poke_t &peek_poke;
  std::vector<spi_flash_endpoint> endpoints;
  bool initialized = false;
  uint64_t cycles = 0;
public:
  spi_flash_cycle_coordinator(peek_poke_t &peek_poke,
                             std::vector<spi_flash_endpoint> endpoints)
      : peek_poke(peek_poke), endpoints(std::move(endpoints)) {
    if (this->endpoints.empty() || !peek_poke.has_input("reset"))
      throw std::invalid_argument("SPI flash coordinator requires endpoints and PeekPoke reset");
    std::set<std::string> names;
    for (const auto &endpoint : this->endpoints) {
      if (!endpoint.exchange || !peek_poke.has_output(endpoint.request) ||
          !peek_poke.has_input(endpoint.response) ||
          !names.insert(endpoint.request).second || !names.insert(endpoint.response).second)
        throw std::invalid_argument("SPI flash coordinator port binding is missing or duplicated");
    }
  }

  // Returns false when another bridge requests termination. The callback
  // services all other bridge drivers during waits and after every STEP.
  // No target edge may be credited before current-cycle responses are poked.
  bool advance_one(const std::function<bool()> &service_bridges) {
    while (!peek_poke.is_done() || !peek_poke.is_precise_peekable())
      if (!service_bridges()) return false;
    std::vector<uint32_t> requests;
    requests.reserve(endpoints.size());
    for (auto &endpoint : endpoints)
      requests.push_back(peek_poke.peek(endpoint.request, false));
    // Evaluate all same-cycle requests before publishing any responses.
    std::vector<uint32_t> responses;
    responses.reserve(endpoints.size());
    for (size_t i = 0; i < endpoints.size(); ++i) {
      if (requests[i] & ~uint32_t(0x7ff))
        throw std::runtime_error("SPI flash request exceeds its pin layout");
      auto response = endpoints[i].exchange(requests[i]);
      if (response & ~uint32_t(0xf))
        throw std::runtime_error("SPI flash resolved response exceeds four pads");
      responses.push_back(response);
    }
    if (!initialized) {
      // This is the unused PeekPoke reset input, not target reset. Target
      // reset remains the original ResetPulseBridge signal in each request.
      peek_poke.poke("reset", 0, false);
      initialized = true;
    }
    for (size_t i = 0; i < endpoints.size(); ++i)
      peek_poke.poke(endpoints[i].response, responses[i], false);
    peek_poke.step(1, false);
    do {
      if (!service_bridges()) return false;
    } while (!peek_poke.is_done());
    ++cycles;
    return true;
  }
  uint64_t completed_cycles() const { return cycles; }
};
