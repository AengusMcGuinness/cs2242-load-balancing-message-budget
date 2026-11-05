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
| The cited rate-limited pull policy | Source audit in `protocol_fidelity.md` | Qualified deviation. The historical model suppresses idle reminders and has capacity N. Its costs cannot be attributed to the paper's RCPB protocol. The requested labeling option is fulfilled, but exact RCPB evaluation remains outside this change. |
| N=32,100 and lambda=0.7,0.9,0.95; two heavy-tailed families, four SCVs, three prediction models | `results/full/heavy_full_grid/`: 144 workload settings, 41 policy configurations, ten seeds per cell | Covers the full proposed workload grid, preserving the original configurations and adding faithful sampling. The separate MSR heavy suite covers only the original N=32, lambda=0.9 slice. |
| Random versus fixed ties as T grows; separate always-go-left and timing variants | `ties_large/` through T=1000; original `variants/`; deterministic no-refresh round-robin test | Covered. Finite-T results are not presented as exact round robin. |
| Ten paired seeds, uncertainty, regret, ties and estimate error | Seed CSVs, per-seed summary standard errors, separate workload streams and result audits | Covered. Count-only rows reused across prediction labels are not extra independent observations. |
| M/M/1 and fresh two-choice checks | `tests/validate.cpp` | Covered within simulation tolerance. |
| Reproduce Mitzenmacher Figure 4 | Original-duration `fig4_exact/` | Partial: ordering and shape checked, without numerical agreement against extracted plotted values. |
| Double duration until p99 stabilizes; report growth instead of unsettled latency | Original grid's doubling check; all newly flagged heavy cells extended to 2x and 4x | Partial. Unresolved cells remain growth diagnostics. Every unflagged cell in the new full grid has not been doubled; absence of a flag does not establish convergence. |
| Several dispatchers and a mean-field extension if time permits | Existing `multi/` and `mean_field.csv`, with one-dispatcher regression tests | Implemented stretch work, with the report's stated modeling qualifications. |

The proposal's novelty statements were hypotheses rather than established
findings. Reporting every K completions is a published baseline, and neither
the JIQ fallback nor the periodic predicted-work estimate is claimed as a new
algorithm. This correction improves the report's fidelity to the evidence.

The strongest remaining shortfall against the original proposal is the
universal duration-stopping requirement. A complete claim would require
checking the remaining unflagged new cells at doubled duration, extending
cells that still move, and retaining growth/unresolved labels wherever the
stopping criterion fails. The current report states that limit explicitly.
