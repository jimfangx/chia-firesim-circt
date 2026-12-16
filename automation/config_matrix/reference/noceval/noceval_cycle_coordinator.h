#pragma once
#include "bridges/peek_poke.h"
#include <cstdint>
#include <functional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

using noceval_words = std::vector<uint32_t>;
using noceval_requests = std::vector<noceval_words>;
enum class noceval_kind { ingress, egress };
struct noceval_endpoint {
  noceval_kind kind;
  std::string request, response;
  unsigned request_width() const { return kind == noceval_kind::ingress ? 66 : 196; }
  unsigned response_width() const { return kind == noceval_kind::ingress ? 131 : 3; }
};
class noceval_backend {
public:
  virtual ~noceval_backend() = default;
  virtual noceval_requests evaluate(const noceval_requests &) = 0;
};

// Contract: one shared original EvalHarness clock, 1:1 with PeekPoke STEP.
// The original source executes its posedge callback on pre-edge requests;
// the native shim retains its response register on that same target edge.
class noceval_cycle_coordinator {
  peek_poke_t &peek_poke;
  noceval_backend &backend;
  std::vector<noceval_endpoint> endpoints;
  noceval_requests requests;
  bool prepared = false, initialized = false, pending = false;
  uint64_t cycles = 0;
  struct integer {
    mpz_t value;
    integer() { mpz_init(value); }
    ~integer() { mpz_clear(value); }
  };
public:
  noceval_cycle_coordinator(peek_poke_t &peek_poke, noceval_backend &backend,
                           std::vector<noceval_endpoint> endpoints)
      : peek_poke(peek_poke), backend(backend), endpoints(std::move(endpoints)) {
    if (this->endpoints.empty() || peek_poke.input_chunks("reset") != 1)
      throw std::invalid_argument("NoCEval requires endpoints and PeekPoke reset");
    std::set<std::string> names;
    for (const auto &e : this->endpoints)
      if (!names.insert(e.request).second || !names.insert(e.response).second ||
          peek_poke.output_chunks(e.request) != (e.request_width() + 31) / 32 ||
          peek_poke.input_chunks(e.response) != (e.response_width() + 31) / 32)
        throw std::invalid_argument("NoCEval endpoint missing, duplicated or wrong width");
  }
  bool settle(const std::function<bool()> &service_bridges) {
    if (prepared) return true;
    while (!peek_poke.is_done() || !peek_poke.is_precise_peekable())
      if (!service_bridges()) return false;
    if (pending) {
      ++cycles;
      pending = false;
    }
    requests.clear();
    for (const auto &e : endpoints) {
      integer value;
      peek_poke.peek(e.request, value.value);
      if (mpz_sgn(value.value) < 0 || mpz_sizeinbase(value.value, 2) > e.request_width())
        throw std::runtime_error("NoCEval request exceeds reviewed bit layout");
      noceval_words words((e.request_width() + 31) / 32, 0);
      size_t count = 0;
      mpz_export(words.data(), &count, -1, sizeof(uint32_t), 0, 0, value.value);
      requests.push_back(std::move(words));
    }
    // Reading a paused horizon must not generate traffic or run a callback.
    prepared = true;
    return true;
  }
  bool advance_one(const std::function<bool()> &service_bridges) {
    if (!settle(service_bridges)) return false;
    auto responses = backend.evaluate(requests);
    if (responses.size() != endpoints.size())
      throw std::runtime_error("NoCEval backend response count differs from endpoints");
    for (size_t i = 0; i < endpoints.size(); ++i) {
      auto width = endpoints[i].response_width();
      if (responses[i].size() != (width + 31) / 32 || responses[i].back() >> (width % 32))
        throw std::runtime_error("NoCEval backend response exceeds reviewed layout");
    }
    prepared = false;
    if (!initialized) {
      peek_poke.poke("reset", 0, false);
      initialized = true;
    }
    for (size_t i = 0; i < endpoints.size(); ++i) {
      integer value;
      mpz_import(value.value, responses[i].size(), -1, sizeof(uint32_t), 0, 0, responses[i].data());
      peek_poke.poke(endpoints[i].response, value.value);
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
