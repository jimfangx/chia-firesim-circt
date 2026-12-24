# Original workload failure propagation

The ordered runtime watches the original egress response's `fatal` bit as a
workload result. It returns simulation exit code 1 after the associated native
target credit completes. It does not wait for another target edge or grant
another source callback to observe a target assertion.

This matters for NoCEval03 and 05, whose unchanged original default workloads
fail their maximum-latency limits. Native NoCEval03 reproduces every original
callback request, response and output byte, including the original `239 > 210`
failure. Its actual native egress register contains the fatal bit after the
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
traffic, thresholds, source RTL and C++ remain unchanged. NoCEval00 and 01
continue to terminate successfully at their original first-success cycles;
zero-cycle runs evaluate no original traffic callbacks.

The existing unordered runtime builder is retained for immutable historical
compile/link sweeps. Use `noceval_ordered_runtime.py` for current runtime builds.
Those historical links do not establish current multi-endpoint runtime
fidelity or source-fatal handling.
