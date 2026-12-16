#pragma once
#include "bridges/peek_poke.h"
#include <cstdint>
#include <functional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

using debug_rob_words = std::vector<uint32_t>;
using debug_rob_requests = std::vector<debug_rob_words>;
enum class debug_rob_kind { push_trace, push_wb, pop_trace };
struct debug_rob_endpoint {
  debug_rob_kind kind;
  std::string request, response;
  unsigned request_width() const {
    return kind == debug_rob_kind::push_trace ? 874 :
           kind == debug_rob_kind::push_wb ? 611 : 34;
  }
};
class debug_rob_backend {
public:
  virtual ~debug_rob_backend() = default;
  // Original pop posedges only copy the preceding negedge's result. This
  // preparation has no queue side effects, including on a stalled clock.
  virtual debug_rob_requests prepare(const debug_rob_requests &) = 0;
  // Pushes use pre-edge captured payloads; pops use post-edge reset/hart.
  // A parity change identifies an actual original clock edge per endpoint.
  virtual void complete(const debug_rob_requests &, const std::vector<bool> &) = 0;
};

class debug_rob_cycle_coordinator {
  peek_poke_t &peek_poke;
  debug_rob_backend &backend;
  std::vector<debug_rob_endpoint> endpoints;
  debug_rob_requests previous, responses;
  bool initialized = false, prepared = false, pending = false;
  uint64_t cycles = 0;

  struct integer {
    mpz_t value;
    integer() { mpz_init(value); }
    ~integer() { mpz_clear(value); }
  };
  debug_rob_requests sample() {
    debug_rob_requests result;
    for (const auto &e : endpoints) {
      integer data;
      peek_poke.peek(e.request, data.value);
      unsigned width = e.request_width();
      if (mpz_sgn(data.value) < 0 || mpz_sizeinbase(data.value, 2) > width)
        throw std::runtime_error("DebugROB request exceeds its reviewed layout");
      debug_rob_words words((width + 31) / 32, 0);
      size_t count = 0;
      mpz_export(words.data(), &count, -1, sizeof(uint32_t), 0, 0, data.value);
      result.push_back(std::move(words));
    }
    return result;
  }
public:
  debug_rob_cycle_coordinator(peek_poke_t &peek_poke, debug_rob_backend &backend,
                             std::vector<debug_rob_endpoint> endpoints)
      : peek_poke(peek_poke), backend(backend), endpoints(std::move(endpoints)) {
    if (this->endpoints.empty() || peek_poke.input_chunks("reset") != 1)
      throw std::invalid_argument("DebugROB requires endpoints and PeekPoke reset");
    std::set<std::string> names;
    for (const auto &e : this->endpoints) {
      bool pop = e.kind == debug_rob_kind::pop_trace;
      if (peek_poke.output_chunks(e.request) != (e.request_width() + 31) / 32 ||
          !names.insert(e.request).second ||
          (pop && (peek_poke.input_chunks(e.response) != 25 || !names.insert(e.response).second)) ||
          (!pop && !e.response.empty()))
        throw std::invalid_argument("DebugROB endpoint missing, duplicated or wrong width");
    }
  }

  // Complete the preceding credited edge before profiling or normal exit.
  // Precise peeks and source callbacks add no target STEP or input tokens.
  bool settle(const std::function<bool()> &service_bridges) {
    if (prepared) return true;
    while (!peek_poke.is_done() || !peek_poke.is_precise_peekable())
      if (!service_bridges()) return false;
    auto current = sample();
    if (pending) {
      std::vector<bool> events;
      for (size_t i = 0; i < endpoints.size(); ++i) {
        unsigned parity = endpoints[i].request_width() - 1;
        events.push_back(((current[i][parity / 32] ^ previous[i][parity / 32]) >> (parity % 32)) & 1);
      }
      backend.complete(current, events);
      pending = false;
      ++cycles;
    }
    previous = std::move(current);
    responses = backend.prepare(previous);
    if (responses.size() != endpoints.size())
      throw std::runtime_error("DebugROB backend response count differs from endpoints");
    for (size_t i = 0; i < endpoints.size(); ++i)
      if (endpoints[i].kind == debug_rob_kind::pop_trace &&
          (responses[i].size() != 25 || responses[i].back() >> 6))
        throw std::runtime_error("DebugROB backend response exceeds 774 bits");
    prepared = true;
    return true;
  }

  bool advance_one(const std::function<bool()> &service_bridges) {
    if (!settle(service_bridges)) return false;
    prepared = false;
    if (!initialized) {
      // This is the unused PeekPoke reset port, not any original target reset.
      peek_poke.poke("reset", 0, false);
      initialized = true;
    }
    for (size_t i = 0; i < endpoints.size(); ++i) {
      if (endpoints[i].kind != debug_rob_kind::pop_trace) continue;
      integer data;
      mpz_import(data.value, responses[i].size(), -1, sizeof(uint32_t), 0, 0, responses[i].data());
      peek_poke.poke(endpoints[i].response, data.value);
    }
    peek_poke.step(1, false);
    pending = true;
    do {
      if (!service_bridges()) return false;
    } while (!peek_poke.is_done());
    return settle(service_bridges);
  }
  uint64_t completed_cycles() const { return cycles; }
};
