// DPI output arguments are fresh C++ locals, not the previous SV values.
// The original ingress callback leaves payload outputs unwritten when valid
// is false. Initialize them to the preceding payload before calling the
// unchanged source. Valid flits are overwritten in full. Reset still has the
// original RTL behavior and does not clear the shared C++ traffic state.
// Link with -Wl,--wrap=ingress_tick. Invalid-payload equivalence needs its own
// NoC ready/valid audit; do not assume every consumer ignores invalid bits.
#include <map>
namespace {
struct payload {
  unsigned char head = 0, tail = 0;
  long long egress = 0, unique = 0;
};
std::map<long long, payload> previous;
}
extern "C" void __real_ingress_tick(long long, const char *, long long, unsigned char,
    unsigned char *, unsigned char *, unsigned char *, long long *, long long *);
extern "C" void __wrap_ingress_tick(long long id, const char *config, long long cycle,
    unsigned char ready, unsigned char *valid, unsigned char *head, unsigned char *tail,
    long long *egress, long long *unique) {
  auto &last = previous[id];
  *valid = 0;
  *head = last.head; *tail = last.tail; *egress = last.egress; *unique = last.unique;
  __real_ingress_tick(id, config, cycle, ready, valid, head, tail, egress, unique);
  last = {*head, *tail, *egress, *unique};
}
