# Corrected multicore prototype benchmark

329 runs; seven paired seeds per configuration. Fresh probes now read a consistent queue/sequence pair. Dispatch-path wall time and full dispatcher thread CPU time are separate metrics. Conditions were shuffled with seed 20261210. Superseded pre-fix results remain recoverable from Git commit 1e4e52f and are excluded from the submission.

Protocol messages are logical status/probe operations, not measured physical coherence traffic. Full thread CPU includes polling and busy-waiting; dispatch-path time excludes work between arrivals. Throughput includes worker queue drain.

| Setting | Policy | Messages/request | Mean ± CI (µs) | Median mean | p99 ± CI (µs) | Median p99 | Path ns/request | Thread CPU ns/request |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| exp_frontier | random | 0.000 | 175.1 ± 5.3 | 175.7 | 815.4 ± 42.4 | 819.6 | 82.7 | 4902.6 |
| exp_frontier | round_robin | 0.000 | 106.1 ± 2.4 | 107.1 | 502.9 ± 28.8 | 511.3 | 72.3 | 4901.9 |
| exp_frontier | fresh2 | 4.000 | 67.1 ± 0.9 | 67.4 | 250.1 ± 5.6 | 253.3 | 134.0 | 4902.5 |
| exp_frontier | jiq | 0.469 | 61.7 ± 1.1 | 62.0 | 319.3 ± 9.0 | 322.8 | 99.7 | 4903.3 |
| exp_frontier | completion_ack | 1.000 | 50.3 ± 0.8 | 50.4 | 209.3 ± 6.1 | 209.4 | 127.3 | 4901.8 |
| exp_frontier | periodic_async_T10 | 0.116 | 233.6 ± 3.1 | 232.6 | 670.2 ± 11.5 | 675.8 | 127.4 | 4902.6 |
| exp_frontier | periodic_age_T10 | 0.116 | 81.6 ± 1.0 | 82.0 | 329.7 ± 6.2 | 332.0 | 159.2 | 4902.6 |
| exp_frontier | periodic_sync_T2 | 0.588 | 61.2 ± 0.9 | 61.4 | 233.7 ± 5.5 | 234.4 | 141.2 | 4901.8 |
| exp_frontier | periodic_sync_T5 | 0.235 | 69.3 ± 0.8 | 69.4 | 260.9 ± 4.9 | 260.4 | 140.0 | 4901.9 |
| exp_frontier | periodic_sync_T10 | 0.118 | 76.9 ± 1.0 | 77.2 | 290.1 ± 4.7 | 290.9 | 140.0 | 4903.3 |
| exp_frontier | msr_et_K2 | 0.289 | 58.5 ± 0.9 | 58.6 | 226.2 ± 6.0 | 226.9 | 175.2 | 4903.3 |
| exp_frontier | msr_et_K3 | 0.093 | 66.9 ± 0.9 | 67.1 | 247.3 ± 5.5 | 249.3 | 177.7 | 4901.7 |
| exp_frontier | msr_et_K5 | 0.023 | 79.6 ± 1.1 | 79.6 | 287.9 ± 6.0 | 290.3 | 179.3 | 4902.6 |
| exp_frontier | work_error_comp_th1.5 | 0.025 | 50.3 ± 1.3 | 49.9 | 185.9 ± 6.1 | 187.4 | 136.1 | 4901.9 |
| exp_frontier | work_overrun_th0.75 | 0.374 | 46.1 ± 0.8 | 46.2 | 175.8 ± 6.4 | 175.9 | 138.3 | 4902.6 |
| exp_frontier | work_overrun_th1.5 | 0.065 | 47.7 ± 0.8 | 47.8 | 178.8 ± 6.1 | 179.0 | 138.8 | 4903.4 |
| heavy_alpha | jiq | 0.463 | 311.5 ± 42.3 | 310.6 | 3972.0 ± 905.7 | 3961.2 | 96.5 | 4902.6 |
| heavy_alpha | completion_ack | 1.000 | 162.6 ± 14.0 | 160.8 | 1614.7 ± 250.3 | 1535.4 | 118.2 | 4902.7 |
| heavy_alpha | msr_et | 0.280 | 187.7 ± 14.0 | 187.4 | 1722.6 ± 273.8 | 1642.2 | 173.8 | 4903.4 |
| heavy_alpha | work_completion_ack | 1.000 | 148.6 ± 13.0 | 146.2 | 1329.7 ± 416.0 | 1194.5 | 118.3 | 4900.0 |
| heavy_alpha | work_error_completion | 0.054 | 147.3 ± 12.3 | 143.5 | 1330.2 ± 421.7 | 1202.0 | 128.8 | 4902.6 |
| heavy_alpha | work_periodic | 0.588 | 141.8 ± 12.9 | 138.8 | 1250.1 ± 413.1 | 1146.8 | 140.1 | 4901.7 |
| heavy_alpha | work_overrun | 0.177 | 140.1 ± 12.9 | 136.3 | 1246.4 ± 406.9 | 1126.3 | 132.8 | 4902.0 |
| heavy_alpha | adaptive_darc | 0.176 | 139.7 ± 12.7 | 136.5 | 1247.4 ± 413.7 | 1127.2 | 148.2 | 4901.1 |
| heavy_exp | jiq | 0.463 | 312.9 ± 43.5 | 308.2 | 3916.2 ± 830.5 | 3778.7 | 96.6 | 4902.6 |
| heavy_exp | completion_ack | 1.000 | 164.0 ± 14.4 | 162.6 | 1630.4 ± 309.9 | 1514.5 | 118.6 | 4902.5 |
| heavy_exp | msr_et | 0.281 | 187.8 ± 12.8 | 186.3 | 1709.0 ± 229.3 | 1638.3 | 174.0 | 4901.8 |
| heavy_exp | work_completion_ack | 1.000 | 207.5 ± 12.8 | 202.7 | 2160.3 ± 319.2 | 2121.6 | 117.6 | 4901.9 |
| heavy_exp | work_error_completion | 0.137 | 212.0 ± 13.4 | 213.4 | 2234.2 ± 237.2 | 2147.2 | 127.3 | 4901.7 |
| heavy_exp | work_periodic | 0.588 | 169.9 ± 11.5 | 169.4 | 1473.1 ± 279.8 | 1404.2 | 135.9 | 4902.7 |
| heavy_exp | work_overrun | 0.376 | 157.0 ± 12.7 | 154.4 | 1443.1 ± 295.9 | 1401.4 | 131.9 | 4903.3 |
| heavy_exp | adaptive_darc | 0.281 | 188.3 ± 14.0 | 187.6 | 1725.1 ± 245.7 | 1634.9 | 180.0 | 4903.4 |
| bimodal_darc | jiq | 0.469 | 123.4 ± 6.7 | 122.3 | 833.9 ± 55.7 | 825.8 | 98.3 | 4902.4 |
| bimodal_darc | completion_ack | 1.000 | 82.8 ± 4.6 | 82.5 | 559.8 ± 33.0 | 557.4 | 124.6 | 4903.2 |
| bimodal_darc | msr_et | 0.247 | 108.3 ± 4.3 | 107.8 | 611.5 ± 34.7 | 597.8 | 175.3 | 4901.2 |
| bimodal_darc | work_completion_ack | 1.000 | 75.0 ± 4.3 | 74.2 | 419.0 ± 45.4 | 399.4 | 125.1 | 4901.9 |
| bimodal_darc | work_error_completion | 0.038 | 75.2 ± 4.7 | 74.2 | 418.8 ± 47.2 | 397.3 | 133.3 | 4902.4 |
| bimodal_darc | work_periodic | 0.588 | 74.3 ± 4.1 | 73.3 | 413.3 ± 42.2 | 395.2 | 144.6 | 4901.8 |
| bimodal_darc | work_overrun | 0.190 | 73.2 ± 4.1 | 72.2 | 412.0 ± 43.9 | 392.4 | 137.3 | 4903.3 |
| bimodal_darc | adaptive_darc | 0.192 | 73.5 ± 4.1 | 73.1 | 412.0 ± 46.6 | 392.0 | 150.7 | 4902.5 |
| high_rate_500krps | fresh2 | 4.000 | 28.7 ± 0.4 | 28.7 | 105.1 ± 1.3 | 105.0 | 133.4 | 1962.2 |
| high_rate_500krps | completion_ack | 1.000 | 21.7 ± 0.4 | 21.6 | 89.0 ± 1.6 | 89.4 | 129.1 | 1962.2 |
| high_rate_500krps | periodic_async_T10 | 0.116 | 96.3 ± 0.8 | 96.0 | 274.8 ± 4.6 | 275.1 | 127.6 | 1962.3 |
| high_rate_500krps | periodic_age_T10 | 0.116 | 33.6 ± 0.4 | 33.6 | 135.3 ± 2.5 | 134.7 | 158.7 | 1962.7 |
| high_rate_500krps | msr_et_K3 | 0.094 | 27.9 ± 0.2 | 27.9 | 102.1 ± 1.3 | 102.0 | 179.4 | 1961.8 |
| high_rate_500krps | work_error_completion | 0.058 | 20.5 ± 0.1 | 20.5 | 76.3 ± 1.8 | 76.4 | 134.5 | 1963.3 |
| high_rate_500krps | work_overrun | 0.218 | 20.0 ± 0.3 | 19.9 | 74.7 ± 1.1 | 74.9 | 139.1 | 1961.8 |

## Paired work-overrun comparisons

Negative differences favor work-overrun. Margins are 95% Student-t half-widths across seven within-seed differences, unadjusted for multiple comparisons.

| Setting | Baseline | Mean difference (µs) | p99 difference (µs) | Message difference/request |
|---|---|---:|---:|---:|
| heavy_alpha | work_error_completion | -7.20 ± 1.54 | -83.73 ± 45.40 | 0.122 ± 0.002 |
| heavy_alpha | work_completion_ack | -8.55 ± 1.54 | -83.22 ± 36.37 | -0.823 ± 0.001 |
| heavy_alpha | work_periodic | -1.77 ± 0.68 | -3.65 ± 14.61 | -0.412 ± 0.001 |
| heavy_exp | work_error_completion | -55.01 ± 4.53 | -791.10 ± 211.61 | 0.239 ± 0.002 |
| heavy_exp | work_completion_ack | -50.53 ± 5.36 | -717.23 ± 131.64 | -0.624 ± 0.002 |
| heavy_exp | work_periodic | -12.98 ± 1.70 | -29.99 ± 41.64 | -0.213 ± 0.001 |
| bimodal_darc | work_error_completion | -2.07 ± 0.69 | -6.81 ± 4.02 | 0.151 ± 0.003 |
| bimodal_darc | work_completion_ack | -1.83 ± 0.24 | -7.05 ± 2.37 | -0.810 ± 0.003 |
| bimodal_darc | work_periodic | -1.12 ± 0.38 | -1.30 ± 2.54 | -0.398 ± 0.002 |

The work-error trigger with in-progress checks generally sends more reports than the completion-only error trigger at the same threshold. Its advantage is not a matched-budget timing comparison. Reporting every completion and periodic rebuilding are additional operating points.

The optional prediction-quality gate is an auxiliary heuristic, not an implementation of Perséphone DARC. Switching modes does not by itself establish a performance improvement; compare its row against fixed work and MSR policies, including the exponential-noise regime.

Runs are short, single-host busy-spin experiments on non-isolated Linux. Early/late ratios and involuntary context switches are retained as diagnostics, not used to discard unfavorable runs. This is not a production RPC/network benchmark or a proof of stationary tail latency.
