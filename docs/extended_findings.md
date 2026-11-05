The current report is regenerated from duration-reviewed summaries under
`results/full/final_reviewed`. Its audit covers every saved single-dispatcher
configuration, published pull, multiple dispatchers and the held-out trigger.
Growth and inconclusive classifications supersede earlier latency claims.
The detailed findings below preserve the earlier experiment stage.

The original detailed findings below are retained for their saved experiments.
The completed full-grid study, faithful LSQ comparison and larger-interval tie
sweep are reported in [the report](report.tex), its generated
[gap tables](gap_results.tex), and `results/full/proposal_gaps/`. See
[protocol fidelity](protocol_fidelity.md) for the corrected attribution of
sampling and pull results. The new full heavy grid has 59,040 per-seed rows;
the separate MSR heavy grid below still covers only the original setting.

# Extended experiment results

This is a reproducible simulation study, not a claim that any of the routing
rules is new. The application is a latency-sensitive API with identical FIFO
replicas and one dispatcher unless stated otherwise. Every worker has mean
service requirement one. A report costs one message per recipient; a fresh
two-worker probe costs four messages. Each setting uses ten paired seeds, and
`summary.csv` contains per-seed standard errors for every metric. The plots use
Student-t half-widths (`2.262 × SE`) as approximate 95% intervals.

## Validation and experiment coverage

- `tests/validate.cpp` checks analytic moments of bounded Pareto sizes, paired
  random streams, the M/M/1 anchor, fresh JSQ(2), report costs, and the
  completion-count and MSR error invariants.
- `tests/validate_multi.py` checks that the multiple-dispatcher model with one
  dispatcher reproduces four policies in the primary simulator exactly.
- The exponential grid has both `N=32,100` and `λ=0.7,0.9,0.95`, 46 policy
  settings and ten seeds each. Runs at `λ=0.95` use 20,000 time units with
  4,000 warm-up; the other loads use 8,000 and 800.
- The heavy-tail grid has both lognormal and bounded-Pareto service, SCV
  `1,4,16,64`, and exact, uniform-alpha, and exponential prediction noise.
  It fixes `N=32, λ=0.9`, uses 39 policy settings and ten seeds per cell,
  and runs for 10,000 time units with 2,000 warm-up. The driver supports the
  full six-setting `N,λ` grid through `--full-grid`.
- Sparse-feedback comparisons cover the six exponential `N,λ` settings,
  completion-count and MSR triggers at five thresholds, plus synchronous,
  staggered, shared exponential and independent exponential report clocks.
- Design variants cover fixed/random ties, always-go-left, report staggering,
  age correction, and two overtime rules for predicted work.
- A separate multiple-dispatcher study uses 1, 2, 4 and 8 dispatchers. Each
  sees only its own assignments. Worker reports to all dispatchers are charged
  once per recipient, and intervals scale with dispatcher count to hold the
  target message rate fixed.

## Figure 4 reproduction

`results/full/fig4_exact` runs the paper's settings (`N=100, λ=0.9`, 50,000
total time units with the first 5,000 discarded) for one choice, round robin, two stale choices,
the time-based rule and record insert. The ordering matches the paper's
Figure 4: record insert < time-based < two stale choices < one choice. At
`T=10` the means are 3.06, 4.46, 5.10 and 9.99. Only the paper's text, not
its plotted values, could be extracted, so this is a check of ordering and
shape. Fixed tie order gives 3.00 versus 3.05 for random ties, which agrees
with the paper's footnote.

## Exponential service

At `N=100, λ=0.9`, the mean response is 9.97 for random routing versus the
M/M/1 reference 10. Fresh JSQ(2) gives 2.65 versus the large-system reference
about 2.61. At `λ=0.95`, the longer random-routing run gives 20.15 versus the
M/M/1 reference 20. The separate p99 convergence check reaches 91.34 at an
8,000-unit horizon, consistent with the exponential M/M/1 reference of about
92.1. These checks support the event and warm-up accounting.

| Rule, `N=100, λ=0.9` | Messages/job | Mean response | p99 response |
| --- | ---: | ---: | ---: |
| Random | 0 | 9.97 | 46.01 |
| Round robin | 0 | 5.21 | 24.06 |
| Periodic record insert, `T=10` | 0.111 | 3.05 | 10.78 |
| Completion count, `K=9` | 0.111 | 4.27 | 12.97 |
| JIQ | 0.938 | 1.07 | 4.99 |
| Fresh JSQ(2) | 4.000 | 2.65 | 8.93 |

The measured budget, rather than a formula alone, determines comparisons.
The completion-count crossover depends on load and report frequency; the
all-policy curves in `results/full/exponential_all/plots` show the full grid.
The work-aware policies in this exponential grid have **exact job sizes** and
are oracle-style upper bounds. They should not be compared as if they had the
same information as the count-only or idle-token policies.

### Message-budget frontier

`scripts/frontier.py` lists, per setting, the rules that no other rule beats
at equal or lower measured cost (`results/full/frontier_exponential.csv`,
which merges the exponential and sparse suites). These are point-estimate
frontiers; nearby rules with overlapping intervals are not established as
distinct winners. The broad pattern holds in
all six `N,λ` settings. MSR-ET leads below about 0.3 messages/job, for
example mean 2.42 at 0.093 messages/job at `N=100, λ=0.9`. Reports every `K`
completions lead from 0.3 to 0.5, and JIQ leads near one message/job. At
`N=32, λ=0.95`, reports every two completions (0.500 messages/job, mean 1.88,
p99 7.35) beat JIQ (0.565, mean 2.00, p99 10.6). Periodic record insert is on
the frontier only at `λ=0.95, N=100`. The suppressed idle-token variant is never on it; its measured costs do not replicate the cited RCPB policy.

### Herding from unsynchronized refresh

At 0.111 messages/job (`N=100, λ=0.9`), mean response is 3.05 with
synchronized reports, 3.29 with a shared exponential clock, 6.07 with
staggered reports, 15.37 with independent exponential clocks, and 29.66 for
the one-worker probabilistic LSQ approximation. Its mean grows linearly with its sampling interval:
6.9, 15.4, 29.7 and 58.0 at matched `T=2,5,10,20`. Its queues are stable (no
growth flag), so this is herding onto just-refreshed workers rather than
instability. Age correction gives 2.97 for staggered reports and 3.98, 3.32,
2.68 and 4.64 for the one-worker probabilistic LSQ approximation at `T=10,5,2,20` (`results/full/variants`,
suite `lsq_age`).

## Heavy tails and prediction error

At `N=32, λ=0.9`, lognormal SCV 16, periodic Least-Loaded-Total with `T=2`
uses 0.556 reports/job. With exact, alpha (`α=0.5`), and exponential
predictions, its mean response is 1.65, 2.12 and 3.68; p99 is 14.1, 16.8
and 28.5. The count-based periodic record-insert rule at the same report rate
has mean 4.56 and p99 40.9. The corresponding JIQ figures are mean 4.16,
p99 64.8, and 0.757 messages/job. All of these selected cells have no queue
growth flag in the 10,000-unit runs.

The conclusion depends on prediction quality and service shape. For
bounded-Pareto SCV 16 with exponential prediction noise, Least-Loaded-Total
at `T=2` has mean 2.95 versus 2.65 for count-based record insert, although
its p99 is lower (17.6 versus 22.7). Exact predictions make the dispatcher's
estimated remaining work exact from its own assignments, so work reports are
redundant in this model; that is an information boundary case, not a practical
zero-message performance claim.

Some high-variance policies show later queues substantially larger than
earlier queues. The heavy summary flags 15 of 117 lognormal SCV 16 cells,
19 of 117 lognormal SCV 64 cells, and 18 of 117 bounded-Pareto SCV 64 cells.
Their finite-horizon mean and p99 should be read as transient diagnostics,
not stationary latency estimates. The queue-growth flag itself is a heuristic,
so absence of a flag does not prove convergence.

The heavy grid's frontier (`results/full/frontier_heavy.csv`, merging
`heavy_all` and `heavy_sparse_all`) separates by prediction quality. With
`α=0.5`, predicted-work rules hold nearly the whole frontier: the work-error
trigger leads below about 0.05 messages/job, and periodic Least-Loaded-Total
leads above that. With exponential noise, count-based rules win almost
everywhere. Among them, MSR-ET leads at low budgets for every bounded-Pareto
SCV and lognormal SCV ≤ 4, and completion counts lead from about 0.06–0.3
messages/job.

MSR-DT degrades with size variance. Across its five thresholds its mean is
2.2–3.6 at SCV 1, 4.9–8.0 at SCV 4, 15–21 at SCV 16, and 67–76 for bounded
Pareto at SCV 64, where the lognormal cells are flagged. A worker held by a
long job looks empty under mean-rate emulation, and a departure trigger
never fires while it has no departures. Under exponential noise,
Least-Loaded-Updated (one message per completion) is worse than periodic
Least-Loaded-Total at `T=2`: p99 68.4 versus 28.5 at lognormal SCV 16. This
comes with higher mean routing regret (4.15 versus 2.57). Each job retains its
original noisy prediction. A completion updates the worker that just finished,
while a periodic report also updates a worker held by a long job. This
difference in which workers report is consistent with the regret gap;
at the same 0.556-message periodic cost, independent exponential clocks give
mean 4.51 versus 3.68 for synchronized reports, while fixed staggering gives
3.64. Timing alone therefore does not explain the completion-triggered result.

## Feedback timing and estimator design

At `N=100, λ=0.9, T=10`, synchronous record insert has mean 3.05 and p99
10.78. Staggering the same number of reports raises these to 6.07 and 15.93:
workers that recently reported look deceptively light. Age correction on the
staggered board lowers the figures to 2.97 and 10.66. The variant sweep also
records fixed worker order, always-go-left, and overtime choices.

In the same exponential setting, an MSR departure-triggered report every nine
completions uses 0.111 messages/job and gives mean 3.18, versus 4.27 for the
basic completion-count estimate at the same cost. The MSR error-triggered
variant at threshold three sends 0.093 messages/job and gives mean 2.42.
These are published state-estimation ideas; see `literature_and_novelty.md`.

## Held-out calibration of a work-error trigger

The experimental predicted-work error trigger was calibrated on five pilot
seeds, then evaluated on ten disjoint seeds. For lognormal SCV 16,
exponential prediction noise and a 0.25-message/job target, pilot calibration
selected a threshold of 0.5. On held-out seeds it used 0.220 messages/job,
with mean 5.61 and p99 70.8. Periodic Least-Loaded-Total at a preset
0.25-message/job target used 0.250 messages/job, with mean 4.84 and p99 33.6.
The trigger loses in this setting. Its report rate is slightly lower, so this
is a budget-near comparison rather than exact cost matching. The next research
question is how to report state that helps *routing* instead of simply
thresholding local reconstruction error.

## Several dispatchers and a mean-field approximation

At `N=32, λ=0.9` and approximately 0.1 report per job, local RI-2 mean
response rises from 3.83 with one dispatcher to 18.63 with eight. At
approximately 0.5 report per job it rises from 3.10 to 6.41. Full-scan local
record insert can herd even more severely when dispatchers independently
accumulate partial assignment histories. This is a model of report fan-out to
all dispatchers; alternative message-network accounting could change the
comparison.

The truncated mean-field ODE tracks the joint fraction `p(q,b)` of workers
with true queue length `q` and board count `b`, with exponential service,
two independent board samples, and synchronous report resets. RI-2 increments
both `q` and `b` on assignment; stale two-choice increments only `q`.
At `λ=0.9, T=10`, it predicts mean response 3.654 for RI-2 and 5.060 for
stale two-choice, close to finite `N=100` values 3.684 and 5.096 in the
variant sweep. Halving the integration step from 0.1 to 0.05 changes both
predictions by less than 0.0001. This checks one operating point; it does
not establish an error bound for finite `N`.

## Reproducibility and limits

`results/full/heavy_all`, `exponential_all`, `sparse_all`, `variants`,
`multi`, and the standalone convergence/calibration/mean-field CSVs contain
the measured data. The `scripts/` directory contains the manifests and
regeneration commands. Arrivals, service sizes, prediction noise and routing
draws use separate streams so paired policies see the same underlying jobs.
The model omits network delay, heterogeneous workers, customer workloads and
dispatcher failures. All 1,212 main exponential and heavy-tail policy cells
were rerun at twice the horizon and warm-up. Every mean and p99 change fell
within the sum of the two 95% half-widths. Of these, 1,154 also had no queue
growth flag in either run. The other 58 heavy-tail cells had a growth flag and
remain transient diagnostics; doubling once does not prove stationarity.
The comparison is saved in `results/full/horizon_doubling.csv`.
