// The original DPI pop sets only trace_valid when its queue is empty or its
// head still waits for writeback. DPI `output` arguments do not carry their
// previous values into that call. Initialize them before calling the unchanged
// source function, so Verilator never copies uninitialized C++ output locals.
// Valid traces are overwritten in full by the original implementation.
// Link the source backend with -Wl,--wrap=debug_rob_pop_trace.
#include <cstring>
extern "C" void __real_debug_rob_pop_trace(
    int, char *, long long *, long long *, int *, char *, char *,
    long long *, long long *, long long *);
extern "C" void __wrap_debug_rob_pop_trace(
    int hartid, char *valid, long long *iaddr, long long *insn, int *priv,
    char *exception, char *interrupt, long long *cause, long long *tval,
    long long *wdata) {
  *valid = 0;
  *iaddr = *insn = *cause = *tval = 0;
  *priv = 0;
  *exception = *interrupt = 0;
  std::memset(wdata, 0, 64);
  __real_debug_rob_pop_trace(hartid, valid, iaddr, insn, priv, exception,
                            interrupt, cause, tval, wdata);
}
