# Fidelity to the original proposal

The implementation closely follows the proposed experimental design. Coverage
of the policies and workload grid should be distinguished from exact paper
replication and evidence that a latency estimate has stabilized.

| Proposal commitment | Evidence in the repository | Assessment |
| --- | --- | --- |
| One dispatcher, identical FIFO workers, Poisson arrivals, mean-one sizes | `src/sim_full.cpp`; analytic queue checks in `tests/validate.cpp` | Matches the proposed model. |
| Charge each report, idle message, probe and reply | Explicit `probe_requests`, `probe_replies`, `status_messages`; total decomposition invariant | Matches the accounting model; measured costs drive comparisons. |
| Periodic, idle, fresh-probe, predicted-work, and sampling families | Main manifests and saved seed CSVs | Covered, subject to the pull qualification below. |
| LSQ-Sample(d) | `lsq_sample_d`, distinct samples after route/increment; d=1,2 in the heavy grid and d=1,2,4 in the six-setting exponential comparison | Faithful sampling and state-update order; continuous-time, single-dispatcher specialization of a slotted multi-dispatcher paper. The legacy one-worker probabilistic model is separately labeled. |
| The cited rate-limited pull policy | Source audit in `protocol_fidelity.md` | Implemented and evaluated as `pull_rcpb` and `pull_rcpb_c1`, with continuing idle reminders and charged duplicate/overflow transmissions. The old suppression variant remains separately labeled. These are finite-system protocol evaluations, not replications of asymptotic theorems. |
| N=32,100 and lambda=0.7,0.9,0.95; two heavy-tailed families, four SCVs, three prediction models | `results/full/heavy_full_grid/`: 144 workload settings, 41 policy configurations, ten seeds per cell | Covers the full proposed workload grid, preserving the original configurations and adding faithful sampling. The separate MSR heavy suite covers only the original N=32, lambda=0.9 slice. |
| Random versus fixed ties as T grows; separate always-go-left and timing variants | `ties_large/` through T=1000; original `variants/`; deterministic no-refresh round-robin test | Covered. Finite-T results are not presented as exact round robin. |
| Ten paired seeds, uncertainty, regret, ties and estimate error | Seed CSVs, per-seed summary standard errors, separate workload streams and result audits | Covered. Count-only prediction labels are not extra independent observations. Added observers measure distinct-worker ties after warm-up and all-worker work error by report age; legacy diagnostic definitions remain documented. |
| M/M/1 and fresh two-choice checks | `tests/validate.cpp` | Covered within simulation tolerance. |
| Reproduce Mitzenmacher Figure 4 | Original-duration `fig4_exact/` | Quantified: six intervals per curve are extracted from the author PDF, with source hash and reading allowance. Random and record insert agree within that allowance; stale two-choice and time-based residuals are reported. Exact numerical agreement remains unestablished. |
| Double duration until p99 stabilizes; report growth instead of unsettled latency | Duration comparisons for every saved single-dispatcher configuration, the published pull study, all 28 multiple-dispatcher configurations, and held-out calibration seeds | The missing coverage is closed. Each cell is checked at doubled duration and extended according to the stated stopping rule. Repeated growth and results inconclusive at the declared cap retain those labels and are excluded from current latency comparisons. A finite check is not proof of stationarity. |
| Several dispatchers and a mean-field extension if time permits | Existing `multi/` and `mean_field.csv`, with one-dispatcher regression tests | Implemented stretch work, with the report's stated modeling qualifications. |

The proposal's novelty statements were hypotheses rather than established
findings. Reporting every K completions is a published baseline, and neither
the JIQ fallback nor the periodic predicted-work estimate is claimed as a new
algorithm. This correction improves the report's fidelity to the evidence.

The final methods and coverage are implemented. Scientific qualifications
remain: numerical Figure 4 residuals are visible, finite duration checks do
not prove stationarity, and growth or inconclusive cells are not treated as
stationary latency estimates. The regenerated report uses the current
`final_reviewed` summaries; historical CSVs remain available.
