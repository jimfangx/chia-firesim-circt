# Original workload failure propagation

The ordered runtime watches the original egress response's `fatal` bit as a
workload result. It returns simulation exit code 1 after the associated native
target credit completes. It does not wait for another target edge or grant
another source callback to observe a target assertion.

This matters for NoCEval03 and 05, whose unchanged original default workloads
fail their maximum-latency limits. Their full native runs reproduce every
original callback request, response and output byte, including the original
`239 > 210` and `1851 > 1500` failures. A separate read-only probe also confirms
NoCEval03's actual native egress register contains the fatal bit after the
original final edge. The former host loop ignored that result and attempted an
additional callback. Handling the result at retirement preserves the original
failure boundary independently of optional target assertion instrumentation.

`watched_backend` records a pending result when the literal original source
model computes responses. `noceval_host_runtime` promotes it to a failure only
when the coordinator reports a completed target credit. A callback computed
for an unfinished, aborted credit does not itself commit a workload failure.
The runtime harvests an already completed credit before another evaluation
could overwrite its pending result.

`firesim_top.cc` propagates the committed failure through the ordinary
simulation exit status. The original target network, response registers,
traffic, thresholds, source RTL and C++ remain unchanged. All seven successful
original defaults terminate at their original first-success cycles; zero-cycle
runs evaluate no original traffic callbacks. The completed nine-design native
F2 suite compares 4,786,046 source callbacks over the actual FPGATop, SDK
bridges, stalled AXI/MMIO transport and production host scheduler. The two
original failures remain failed workloads. This is separate from the ten-platform
compilation baselines and does not pass any untested platform/option combination.

The public `noceval_runtime.py` CLI requires `--callback-order` and dispatches
to `noceval_ordered_runtime.py`. Supply the independently verified original
callback order. Its internal common builder remains available to immutable
historical compile/link sweeps. Those historical links do not establish current
multi-endpoint runtime fidelity or source-fatal handling.
