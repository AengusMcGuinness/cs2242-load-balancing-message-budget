# Multicore CPU dispatcher prototype

This C++20 prototype applies sparse-feedback routing to one dispatcher thread
and six FIFO worker threads. It executes synthetic busy-spin requests on seven
pinned physical cores. Worker-local response logs model replies bypassing the
dispatcher. There is no NIC, DPDK, or network-stack implementation.

The prototype is motivated by microsecond request scheduling, including
Shinjuku and Perséphone. It does not implement their preemption or reserved-core
schedulers. `adaptive_darc` is a historical code identifier for a separate
prediction-quality gate, not an implementation of Perséphone DARC.

## Current results

Read [results/REPORT.md](results/REPORT.md) for the corrected 329-run suite:
seven paired seeds for each of 47 configurations. Both averages with approximate
95% Student-t intervals and medians are reported. The paper uses
`docs/prototype_results.tex` and `docs/figures/prototype_overrun.pdf`, generated
from these measurements by `scripts/build_prototype_results.py` at the repository
root. Raw runs, paired comparisons, diagnostics, source hashes, and plotted
summaries remain in `results/`. Previous results are retained in
`results/history/pre-probe-fix/` and excluded from the updated paper.

## Communication and correctness

* Requests use cache-line-aligned single-producer/single-consumer queues with
  64-byte request descriptors. The queues themselves occupy more than one line.
* Worker reports use a three-slot triple-buffered status mailbox with 64-byte
  payloads. Slot ownership is transferred by acquire/release atomic exchanges.
* Assignment sequence numbers let the dispatcher replay requests that are still
  in transit when a worker report arrives.
* Fresh two-choice probes use a versioned, atomic queue-count/sequence snapshot.
  The version and both fields use sequentially consistent atomics. An overlapping
  update causes a retry; full 64-bit assignment sequence numbers are preserved.
* Optimized and ThreadSanitizer tests cover FIFO ordering, mailbox publication,
  consistent probe pairs, high sequence bits, estimate replay, the in-progress
  check ablation, and accounting for all 14 policies. Passing the sanitizer
  means no races were reported in those tests; it is not a proof of every state.

## Policies

| Policy | Routing score and update mechanism |
|---|---|
| `random`, `round_robin` | Zero-feedback baselines |
| `fresh2` | Probe two workers; charge four logical request/reply operations |
| `completion_ack` | Queue counts; report each completion |
| `jiq` | Idle notifications |
| `periodic_async`, `periodic_sync` | Count reports on independent or aligned schedules |
| `periodic_age` | Independent count reports with estimate-age correction |
| `msr_et` | Mirrored mean-service virtual queue; report large count errors |
| `work_completion_ack` | Predicted work reconstructed at every completion |
| `work_error_completion` | Predicted-work error checked only at completions |
| `work_periodic` | Predicted work reconstructed periodically |
| `work_overrun` | Same error rule with checks during execution and a cooldown |
| `adaptive_darc` | Auxiliary prediction-error gate selecting work or MSR scores |

Work-policy reconstruction uses predictions, reported head age, and a one-mean-
service residual for overdue head jobs. The direct error-trigger comparison
holds its work estimator and threshold fixed. In-progress checks can send more
reports; this ablation does not hold communication cost fixed. Other baselines
show the tradeoff against every-completion and periodic reporting.

## Metric definitions

* `completed_krps`: measured requests divided by the dispatch window plus final
  queue drain, in thousands per second. This is an evaluated load, not a maximum
  capacity measurement.
* `dispatch_rate_krps`: measured requests divided by the window ending at the
  last dispatch; queue drain is excluded.
* `protocol_msgs_per_rpc`: logical status publications, idle notifications, and
  probe request/reply operations per measured request. These are not hardware
  cache-coherence counters or measured network bytes.
* `dispatch_path_ns_per_rpc`: wall time within dispatch iterations, including
  their mailbox processing and queue insertion. Polling between arrivals is
  excluded. This metric replaces the misleading `dispatcher_ns_per_rpc` name.
* `dispatcher_thread_cpu_ns_per_rpc`: Linux `RUSAGE_THREAD` user plus system CPU
  time across the entire measured dispatch window, divided by measured requests.
  It includes between-arrival polling and busy-waiting, and excludes worker
  thread CPU and post-dispatch drain.
* `involuntary_ctx_switches`: dispatcher and worker OS-preemption diagnostics.
* `latency_growth_ratio`: last-quarter / first-quarter mean response by arrival
  order. It is a finite-window diagnostic, not a stability proof.

## Reproduce

From this `dispatchers/` directory:

```sh
make all
make test
make tsan
python3 scripts/run_benchmarks.py --out results/reproduction
```

The benchmark uses 20,000 warm-up and 200,000 measured requests per main run
(about one second), and 30,000 plus 300,000 in the high-rate setting. It shuffles
condition order with a recorded seed. Existing outputs are never overwritten;
choose a new directory. Python requires NumPy and Matplotlib. To regenerate plots
without rerunning hardware measurements:

```sh
python3 scripts/run_benchmarks.py --replot --out results
```

From the repository root, regenerate the paper section and validate all saved
summary values with:

```sh
python3 scripts/build_prototype_results.py
python3 scripts/build_report.py
```

The report includes manual edits, so compiling its existing TeX is separate from
regenerating the original simulator result sections. Synthetic service is clipped
to 0.2 microseconds–50 milliseconds. The Linux host is not isolated from OS work;
pinning threads does not establish interrupt isolation. These are application-
model experiments, not a production RPC or kernel-bypass performance claim.
