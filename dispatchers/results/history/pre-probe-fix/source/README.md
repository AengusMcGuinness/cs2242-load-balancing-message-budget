# Microsecond RPC & Kernel-Bypass Dispatcher Prototype

Multi-core C++20 implementation applying the sparse-feedback queueing theory
results from `cs2242-load-balancing-message-budget` to a Shinjuku / Perséphone /
DPDK-style **single-dispatcher-core + N worker-cores** microsecond RPC runtime.

## Architecture & Memory-Model Guarantees

- **Thread-per-core execution (`include/engine.hpp`, `include/clock.hpp`):**
  1 dedicated dispatcher core + `N` worker cores pinned to distinct non-CPU0
  physical cores (leaving CPU 0 free for OS IRQs). Uses per-CPU calibrated
  invariant `RDTSCP` (~17 ns) immune to per-core BIOS/suspend TSC offsets.
- **C++20 data-race-free lock-free channels (`include/spsc_ring.hpp`):**
  - Forward path (`dispatcher -> worker[i]`): cache-line-aligned lock-free
    `SpscRing<RpcRequest>` (`sizeof(RpcRequest) <= 64B`).
  - Backward status path (`worker[i] -> dispatcher`): **wait-free 3-slot triple
    buffer** (`StatusMailbox`, `sizeof(StatusPayload) <= 64B`). The three slot
    indices `{write_idx, shared_idx & 3, read_idx}` remain a strict permutation
    of `{0, 1, 2}` under `acq_rel` atomic exchanges, guaranteeing zero
    concurrent slot access and strict happens-before ordering under the C++20
    memory model. Verified with **ThreadSanitizer (`make tsan`)** across all 14
    policies.
  - Direct-server-return (DSR) completion model: workers log response times
    core-locally (zero cross-core sharing) like per-core NIC TX queues, so the
    dispatcher observes completions only through explicit status messages.
- **Asynchronous in-flight sequence replay (`include/protocol.hpp`):**
  Each `RpcRequest` stamps its monotonic `worker_seq` and `dispatch_ns`; each
  `StatusPayload` echoes `last_seen_seq`. On report arrival, the dispatcher
  replays exact in-flight dispatches (`seq > last_seen_seq`) so dispatcher and
  worker virtual queues / work mirrors remain synchronized despite asynchronous
  SPSC ring transit delay.

## Implemented Policies (14 Total)

| Policy | Estimator & Trigger | Logical Protocol Msgs/RPC |
| --- | --- | --- |
| `random`, `round_robin` | Zero-feedback baselines | `0.00` |
| `fresh2` | On-demand atomic probe of 2 workers (`LiveProbeLine`) | `4.00` |
| `completion_ack` | Queue-count routing; report on every RPC completion | `1.00` |
| `jiq` | Join-Idle-Queue idle token notifications | `~0.46–0.47` |
| `periodic_async` | Independent per-worker exponential heartbeats (no age decay) | tunable (`1/(λT)`) |
| `periodic_sync` | Globally aligned periodic heartbeats + record-insert | tunable |
| `periodic_age` | Independent heartbeats + zero-message age decay at dispatcher | tunable |
| `msr_et` | Mirrored MSR virtual FIFO; reports on `|Qhat - Q| >= K` (real + virtual completions) | tunable (`~0.02–0.29`) |
| `work_periodic` | Periodic FIFO predicted-work reconstruction (`mean1` overdue floor) | tunable |
| `work_completion_ack` | **Ablation:** predicted-work routing, rebuild on every completion (`ll_updated`) | `1.00` |
| `work_error_completion` | **Ablation:** predicted-work error trigger checked at **completions only** (`ll_error`) | tunable (`~0.02–0.14`) |
| `work_overrun` | Mirrored decaying predicted work + **continuous mid-RPC overrun checks** | tunable (`~0.07–0.38`) |
| `adaptive_darc` | Piggybacks worker relative-error EWMA in `StatusPayload` (0 extra messages); routes via `work_overrun` when error $\le 0.50$ and falls back to `msr_et` under noisy exponential predictions | adaptive |

## Metric Definitions

- **`completed_krps`:** Drain-inclusive completed throughput (`measured_rpcs / drain_elapsed_sec`), measured from warm-up end until the **last measured RPC finishes** (distinct from `dispatch_rate_krps`, which stops at last enqueue).
- **`protocol_msgs_per_rpc`:** Logical protocol status messages per measured RPC (mailbox writes + idle tokens + probe request/reply pairs); not hardware PMU cache-coherence event counts.
- **`involuntary_ctx_switches`:** Total Linux `RUSAGE_THREAD` `ru_nivcsw` delta across dispatcher and all workers during each run.
- **Both summaries reported:** All tables and plots show **both** cross-seed **Mean ± 95% Student-$t$ CI** and **Median** across 7 paired seeds.

## Build, Test, TSan, and Benchmark

```sh
cd dispatchers
make all
make test    # Optimized unit + multi-threaded invariant & ablation tests
make tsan    # ThreadSanitizer (-fsanitize=thread) race-freedom verification
make bench   # 329 runs: 7 paired seeds, ~1.0s/run (200k measured RPCs)
```

Regenerate plots from saved CSVs:

```sh
python3 scripts/run_benchmarks.py --replot --out results
```

## Verified Hardware Results (Ryzen 7 4800H, 7 Physical Cores, 7 Paired Seeds, ~1.0 s/run)

### 1. Exponential Microsecond RPCs (`N=6, λ=0.85, 25 µs`, `203.9 kRPS` completed, `0.98 s/run`)

| Policy | Protocol Msgs/RPC | Mean (µs) ± 95% CI | Med Mean | p99 (µs) ± 95% CI | Med p99 | Disp CPU (ns) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `random` | 0.000 | `174.9 ± 5.1` | 175.6 | `814.5 ± 42.0` | 817.5 | 83.0 |
| `round_robin` | 0.000 | `106.9 ± 3.0` | 106.8 | `513.7 ± 40.7` | 512.3 | 72.6 |
| `periodic_async` (`T=10`) | 0.116 | **`234.0 ± 2.4`** | 234.0 | `666.3 ± 7.2` | 666.7 | 126.6 |
| `periodic_age` (`T=10`) | 0.116 | **`81.7 ± 1.3`** | 80.9 | **`329.4 ± 6.0`** | 330.3 | 158.1 |
| `msr_et` (`K=3`) | **0.093** | **`67.0 ± 0.7`** | 66.9 | **`247.9 ± 5.1`** | 245.9 | 174.5 |
| `fresh2` | 4.000 | `66.5 ± 0.9` | 66.8 | `248.3 ± 5.2` | 249.8 | 132.7 |
| `completion_ack` | 1.000 | `50.2 ± 0.8` | 50.4 | `208.8 ± 6.1` | 208.6 | 125.3 |
| `work_overrun` (`θ=1.5`, α=0.5) | **0.065** | **`47.8 ± 0.9`** | 47.9 | **`179.2 ± 6.6`** | 179.3 | 138.3 |

### 2. Unconfounded Mid-RPC Overrun Ablation (`N=6, λ=0.85, 25 µs`, `~203.8 kRPS`, `0.98 s/run`)

Comparing `work_completion_ack`, `work_error_completion` (**mid-RPC checks disabled**), and `work_overrun` (**mid-RPC checks enabled**) holds the predicted-work estimator and threshold $\theta=1.0$ identical:

| Workload | Policy | PMsg/RPC | Mean (µs) ± 95% CI | Med Mean | p99 (µs) ± 95% CI | Med p99 | WorkFr |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lognormal SCV=16, **exp noise** | `completion_ack` (count) | 1.000 | `163.2 ± 13.9` | 165.1 | `1610.0 ± 263.5` | 1514.2 | — |
| Lognormal SCV=16, **exp noise** | `work_completion_ack` | 1.000 | `207.8 ± 13.0` | 203.2 | `2191.7 ± 289.5` | 2087.8 | — |
| Lognormal SCV=16, **exp noise** | `work_error_completion` | 0.137 | `211.9 ± 12.9` | 211.0 | `2289.9 ± 317.1` | 2178.1 | — |
| Lognormal SCV=16, **exp noise** | `work_periodic` (`T=2`) | 0.588 | `170.2 ± 14.0` | 169.5 | `1487.5 ± 300.7` | 1373.3 | — |
| Lognormal SCV=16, **exp noise** | **`work_overrun`** | **0.376** | **`156.4 ± 12.6`** | **153.2** | **`1435.5 ± 287.5`** | **1381.1** | — |
| Lognormal SCV=16, **exp noise** | `adaptive_darc` | 0.281 | `188.2 ± 15.0` | 188.4 | `1741.3 ± 316.4` | 1648.1 | **0.00** |
| Lognormal SCV=16, **±50% noise** | `completion_ack` (count) | 1.000 | `162.3 ± 14.0` | 160.2 | `1590.5 ± 261.5` | 1503.0 | — |
| Lognormal SCV=16, **±50% noise** | `work_completion_ack` | 1.000 | `148.9 ± 13.0` | 145.3 | `1361.6 ± 452.2` | 1236.9 | — |
| Lognormal SCV=16, **±50% noise** | `work_error_completion` | 0.054 | `148.1 ± 12.1` | 145.1 | `1336.4 ± 415.1` | 1219.8 | — |
| Lognormal SCV=16, **±50% noise** | **`work_overrun`** | **0.176** | **`139.6 ± 12.7`** | **136.8** | **`1233.8 ± 393.2`** | **1130.6** | — |
| Lognormal SCV=16, **±50% noise** | `adaptive_darc` | 0.176 | `139.8 ± 13.0` | 136.7 | `1251.5 ± 422.1` | 1137.7 | **1.00** |
| Bimodal 95/5, **class-noisy** | `completion_ack` (count) | 1.000 | `82.4 ± 4.5` | 81.6 | `561.7 ± 32.8` | 554.7 | — |
| Bimodal 95/5, **class-noisy** | `work_error_completion` | 0.038 | `74.9 ± 4.4` | 74.3 | `418.1 ± 46.0` | 397.2 | — |
| Bimodal 95/5, **class-noisy** | **`work_overrun`** | **0.191** | **`73.3 ± 4.3`** | **73.0** | **`411.2 ± 44.0`** | **394.6** | — |
| Bimodal 95/5, **class-noisy** | `adaptive_darc` | 0.190 | `73.2 ± 4.4` | 72.9 | `411.8 ± 45.3` | 391.3 | **1.00** |

**Paired 7-seed differences (`work_overrun` minus completion-only work baselines, 95% Student-$t$ CIs):**
- **Lognormal SCV=16, exp noise:**
  - vs. `work_error_completion`: $\Delta\text{mean} = -55.54 \pm 6.11\ \mu\text{s}$, $\Delta\text{p99} = -854.35 \pm 246.90\ \mu\text{s}$ (**−37% p99**).
  - vs. `work_completion_ack`: $\Delta\text{mean} = -51.47 \pm 5.08\ \mu\text{s}$, $\Delta\text{p99} = -756.23 \pm 174.84\ \mu\text{s}$ (**−35% p99** at **2.7× fewer messages**).
- **Lognormal SCV=16, bounded ±50% noise:**
  - vs. `work_error_completion`: $\Delta\text{mean} = -8.49 \pm 1.90\ \mu\text{s}$, $\Delta\text{p99} = -102.56 \pm 48.87\ \mu\text{s}$.
  - vs. `work_completion_ack`: $\Delta\text{mean} = -9.34 \pm 2.11\ \mu\text{s}$, $\Delta\text{p99} = -127.75 \pm 77.83\ \mu\text{s}$ (at **5.7× fewer messages**).
- **Bimodal 95/5, class-noisy:**
  - vs. `work_error_completion`: $\Delta\text{mean} = -1.54 \pm 0.32\ \mu\text{s}$, $\Delta\text{p99} = -6.90 \pm 3.49\ \mu\text{s}$ (tightly bounded class predictions rarely underestimate elephants severely, so most gain over count routing is already captured by work estimation).

### 3. High-Rate Stress (`509.6 kRPS` Completed, `10 µs` Mean Exp, `0.59 s/run`, 7 Seeds)

| Policy | PMsg/RPC | Mean (µs) ± 95% CI | Med Mean | p99 (µs) ± 95% CI | Med p99 | DispNs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `fresh2` | 4.000 | `28.0 ± 0.3` | 28.2 | `103.2 ± 1.3` | 103.6 | 133.7 |
| `msr_et` (`K=3`) | **0.094** | **`27.7 ± 0.2`** | 27.7 | **`101.8 ± 1.3`** | 102.4 | 184.3 |
| `completion_ack` | 1.000 | `21.5 ± 0.3` | 21.4 | `89.2 ± 2.6` | 89.0 | 129.6 |
| `work_error_completion` | **0.057** | `20.3 ± 0.2` | 20.3 | `76.2 ± 1.6` | 76.8 | 136.7 |
| `work_overrun` | **0.218** | **`19.5 ± 0.2`** | 19.6 | **`73.7 ± 1.7`** | 74.0 | 140.4 |
| `periodic_async` (`T=10`) | 0.116 | `96.7 ± 1.0` | 96.3 | `274.8 ± 2.9` | 274.5 | 128.6 |
| `periodic_age` (`T=10`) | 0.116 | **`33.6 ± 0.4`** | 33.6 | **`136.2 ± 2.1`** | 136.3 | 160.4 |

## Generated Artifacts

- `results/raw_runs.csv` — 329 per-seed hardware measurements (including `completed_krps`, `dispatch_rate_krps`, `involuntary_ctx_switches`, `latency_growth_ratio`)
- `results/summary.csv` — aggregated means ± 95% CIs, medians, min/max, and diagnostics
- `results/fig_exp_frontier.pdf` / `.png`
- `results/fig_async_herding.pdf` / `.png`
- `results/fig_overrun_ablation.pdf` / `.png`
