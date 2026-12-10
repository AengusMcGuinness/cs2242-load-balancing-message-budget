# Load balancing on a message budget

CS2242 project by Aengus McGuinness. The application is a latency-sensitive API
service with one dispatcher and identical FIFO worker replicas. A request has a
service requirement and must be placed immediately. The dispatcher observes its
own placements, but worker completions are invisible unless a worker reports.
The objective is to reduce client response time subject to a status-message budget.

The initial baseline below used exponential service only. The extended study
is implemented separately in `src/sim_full.cpp`, preserving the original
baseline and its saved figures while adding the remaining experiments.

## Multicore CPU prototype

The [C++20 prototype](dispatchers/README.md) evaluates sparse worker feedback on
pinned CPU threads. It adds checks during request execution to the completion-only
work-error trigger. [Current hardware results](dispatchers/results/REPORT.md)
include paired ablations, logical message costs, and separate dispatch-path and
full thread-CPU timings. The report replaces the earlier vLLM future-work section
with this evaluated application model. It does not implement network I/O.

## Final validation and current report

The final report is `docs/report.pdf`, written as a single-column theoretical
computer science paper with an abstract, formal model, contributions, and
validation appendices. The simulator results use two figures and three compact tables, with supporting
comparisons in the appendices. A separate prototype section adds one figure and
one compact table. Its generated source is `docs/prototype_results.tex`;
`scripts/build_prototype_results.py` regenerates only that section and its figure.
Its source is `docs/report.tex`, with generated result
sections in `docs/final_results.tex` and `docs/report_appendix.tex`.
`scripts/build_final_results.py` regenerates both result files from saved data,
using `scripts/report_results_layout.py` to separate the core findings from
supporting results;
`scripts/build_report.py` compiles the PDF. Current latency comparisons use
`results/full/final_reviewed/`, which retains each configuration's latest
checked duration and explicit `duration_status`. Final plots and frontiers exclude both
repeated growth and results inconclusive at the declared duration cap. They also
exclude the earlier `lsq_sample` (`lsq_prob_one`) and `pull`
(`pull_suppressed`) variants. Their implementations, manifests, and saved
measurements remain available for historical reproducibility; no raw rows are
deleted. Published `lsq_sample_d`, `pull_rcpb`, and `pull_rcpb_c1` remain eligible.
The atlas index separately records `excluded_legacy_rules`; `omitted_rules`
counts legacy exclusions plus growing or inconclusive rules.
Historical CSVs remain unchanged.
The duration audit covers 7,174 configuration labels: 6,942 pass, 207 show
repeated finite-window growth, and 25 remain inconclusive at the cap.
The [plot atlas](results/full/final_reviewed/budget_atlas.pdf) shows current
mean and p99 budget curves for all 150 workload settings; exact-size work
oracles and the two earlier protocol variants are excluded.

The completion work adds:

- `final_convergence/`: duration checks for every configuration in the eight
  saved single-dispatcher suites, including initially unflagged cells.
- `pull_published/` and `pull_convergence/`: the paper's continuing idle
  reminders, with token capacities N and one, charging duplicates and overflow.
- `multi_convergence/` and `calibration_convergence/`: checks for all multiple-
  dispatcher configurations and preserved held-out seeds 6–15.
- `fig4_digitized/`: numerical extraction of six intervals per published curve,
  source hash, reading allowance and explicit residual discrepancies.
- Report Figure 4 uses `fig4_audit/` distinct-worker two-choice results at
  T=2,10,25, with the other policy series and published manuscript readings
  from `fig4_digitized/`. `scripts/plot_fig4_corrected.py` regenerates this
  figure from the saved CSVs; the historical with-replacement plot is preserved.
- `time_based_reference/`: an independent exponential-service implementation
  checks the time-based rule at T=10 and T=25; its means agree with the main
  simulator, while the discrepancy from the published plot remains unresolved.
- `diagnostics_final/`: all-worker estimate error by time since actual report,
  distinct-worker score ties after warm-up, and separate uniform-choice counts.

`duration_check_pass` requires adjacent unflagged runs with mean and p99
changes inside sums of seed-based 95% half-widths. Adjacent growth flags stop
as `growth`; otherwise doubling continues up to 16 times the baseline horizon or a total
horizon of 320,000, whichever is smaller.
`unresolved_at_limit` does not pass. These are empirical diagnostics, not proofs
of stationarity. The main audit limits estimated concurrent simulation memory
to five GiB and checkpoints completed runs. Reusing caches assumes identical
simulator semantics; evaluator-only shortcuts are checked for exact preservation
of all 35 CSV fields against commit `da76156`.

See [diagnostic definitions](docs/diagnostic_definitions.md) for the legacy
columns, corrected observer measures, age bands and uncertainty units.

The published pull modes are `pull_rcpb` and `pull_rcpb_c1`; the old `pull`
remains the suppression variant. Unthrottled `lsq_sample_d` remains distinct
from the old probabilistic one-worker approximation. New simulations preserve
all per-seed results; repeating count-only prediction labels does not increase
the number of independent seeds.

To regenerate the simulation checks (the complete audit is substantial):

```sh
c++ -std=c++20 -O3 src/sim_full.cpp -o /tmp/cs224_final
python3 scripts/run_full.py --mode pull --no-plots --workers 2 \
  --output results/full/pull_published
python3 scripts/final_convergence.py --workers 14 --binary /tmp/cs224_final \
  --sources results/full/heavy_full_grid/summary.csv \
    results/full/heavy_sparse_all/summary.csv results/full/exponential_all/summary.csv \
    results/full/sparse_all/summary.csv results/full/lsq_faithful/summary.csv \
    results/full/variants/summary.csv results/full/ties_large/summary.csv \
    results/full/fig4_exact/summary.csv \
  --cache results/full/heavy_full_grid/seed_results.csv \
    results/full/growth_followup/seed_results.csv \
    results/full/lsq_faithful/seed_results.csv results/full/ties_large/seed_results.csv \
  --output results/full/final_convergence
python3 scripts/final_convergence.py --workers 2 --binary /tmp/cs224_final \
  --sources results/full/pull_published/summary.csv \
  --cache results/full/pull_published/seed_results.csv \
  --output results/full/pull_convergence
python3 scripts/check_multi_duration.py
python3 scripts/check_calibration_duration.py
python3 scripts/check_time_based_reference.py
python3 scripts/run_diagnostics.py
```

`final_convergence.py` automatically resumes its local completed-run journal.
Use only semantically compatible caches. `run_full.py` requires `--resume`
with identical code/manifest when its checkpoint already exists; fresh
regenerations can use a new output folder. Simulation journals and executables
are ignored by Git, while final seed data and summaries are committed.

The frontier script excludes the earlier variants by default. Use
`--include-legacy` only when intentionally reproducing a historical analysis.
The complete duration-audit counts still cover all saved configurations,
including those variants.

To regenerate the final analysis after the duration studies finish:

```sh
python3 scripts/review_duration_results.py
python3 scripts/frontier.py \
  results/full/final_reviewed/{heavy_full_grid,heavy_sparse_all,exponential_all,sparse_all,lsq_faithful,variants,ties_large,fig4_exact,pull_by_prediction}/summary.csv \
  --output results/full/frontier_final.csv
python3 scripts/summarize_diagnostics.py
python3 scripts/plot_reviewed_grid.py
python3 scripts/build_final_results.py
python3 scripts/build_report.py
```

The analysis uses NumPy, SciPy and Matplotlib. The final PDF uses the standard
LaTeX article class with Latin Modern fonts, AMS mathematics, booktabs,
microtype, graphicx, geometry, and hyperref.
`build_report.py --texmf /path/to/tree` supports a
local package tree. It runs three LaTeX passes and rejects unresolved references
or overfull boxes. Figure extraction uses PyMuPDF 1.26.7:

```sh
python3 scripts/digitize_fig4.py --paper /path/to/oldinfo-jver-submit.pdf
```

The author PDF URL and SHA-256 are recorded in the extraction JSON. The 0.10-unit
plot-reading allowance is not a confidence interval supplied by the paper.
The time-based curve retains a numerical discrepancy, reported explicitly.

To audit the completed artifacts without rerunning the studies:

```sh
python3 tests/validate_results.py results/full/final_convergence \
  results/full/pull_published results/full/pull_convergence
python3 tests/validate_convergence.py
python3 tests/validate_final_policy_scope.py
python3 tests/validate_report_layout.py
python3 tests/validate_final_artifacts.py
```

## Run

Requires a C++20 compiler, Python 3, and Matplotlib.

```sh
python3 scripts/run.py
```

This compiles `src/sim.cpp`, runs ten paired random seeds, and writes per-seed
metrics, a summary, and two figures under `results/`. Each seed regenerates the
same arrivals, job sizes, random candidate workers, and tie draws for every
policy. For the original paper's longer simulation duration:

```sh
python3 scripts/run.py --mode fig4 --horizon 50000 --warm 5000 --seeds 5 \
  --output results/figure4_exact_duration
```

The simulator can also run one case directly after compilation:

```sh
c++ -std=c++20 -O3 src/sim.cpp -o /tmp/cs224_sim
/tmp/cs224_sim --policy count_report --completions 3 --seed 1
```

## Model and accounting

- Total arrival rate: `N × lambda`; independent exponential service with mean 1.
- A worker serves one job at a time in FIFO order. Routing has no service or
  network delay in this model.
- `random` and `round_robin` send no status messages.
- `fresh2` samples two workers with replacement and charges two probes plus two
  replies, four messages per arrival.
- `stale2` chooses the shorter of two counts from synchronous reports; it does
  not update a count when it places a job.
- `record_insert` scans all workers, chooses uniformly among the lowest posted
  counts, and increments the chosen count on assignment. Every `T` time units,
  all `N` workers report true queue counts.
- `count_report` uses the same record-insert dispatcher. Each worker reports its
  true queue count after every `K` completions. This is an exploratory
  completion-triggered rule, not a novelty claim.
- A worker report costs one message. Dispatcher bookkeeping is free. Messages
  and response times are measured after warm-up through the horizon. A job's
  response time includes service after the horizon if it arrived before it.

For matched budgets, `count_report` uses about `1/K` reports per arrival;
periodic reports use about `1/(lambda T)`. The driver pairs `T=K/lambda` with
`K∈{2,3,5,9,18,36}` and reports actual message counts rather than assuming
the rates match exactly. Error bars in the plots are `2.262 ×` the standard
error across ten seeds (an approximate 95% t interval; per-seed observations
are the independent units).

## Initial result (N=100, lambda=0.9)

| Rule | Reports/job | Mean response | p99 response |
| --- | ---: | ---: | ---: |
| Random | 0 | 10.023 | 45.389 |
| Fresh two choices | 4 | 2.673 | 8.983 |
| Periodic record insert, T=3.33 | 0.333 | 2.411 | 8.566 |
| Completion count, K=3 | 0.333 | 1.721 | 6.759 |
| Periodic record insert, T=10 | 0.111 | 3.074 | 10.870 |
| Completion count, K=9 | 0.111 | 4.273 | 13.000 |

The event-triggered rule wins at the higher sampled reporting rate and loses at
the lower one. This crossover is a useful research question: how should a fixed
message budget be allocated among workers when their completion rates differ?
Using paired seeds, `K=3` reduces mean delay by `0.690 ± 0.014` relative to
the matched periodic run; `K=9` increases it by `1.199 ± 0.030` (95% t
interval half-widths). These intervals quantify run-to-run variation under this
model, not uncertainty about a real deployment.
The current experiment does not establish an optimal trigger or generality
across load levels and service distributions.

Random routing gives 10.023 against the M/M/1 reference mean `1/(1−0.9)=10`.
Fresh two choices gives 2.673 against the many-server reference of about 2.61;
finite `N=100` and sampling error account for some difference. The comparison
to Figure 4 in Mitzenmacher is **partial**: it matches `N=100`, `lambda=0.9`,
mean service 1, synchronous periods, and the one-choice, two-choice and
record-insert policies. The paper's time-based rule is absent from this
original baseline and implemented in the extended simulator below. The longer
run in `results/figure4_exact_duration` matches its stated 50,000 time units
and 5,000-unit warm-up. `results/full/fig4_exact` repeats that duration with
all four Figure 4 policies, including the time-based rule; its ordering matches
the paper (see the extended findings).

## Sources and research direction

- [Mitzenmacher, *How Useful Is Old Information?*](https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf), especially Figure 4 and record insert.
- [van der Boor, Borst and van Leeuwaarden, *Hyper-Scalable JSQ with Sparse Feedback*](https://arxiv.org/abs/1903.02337) compares occasional worker reports with other schemes at matched communication cost.
- [Mendelson and Kuang, *Load Balancing Using Sparse Communication*](https://arxiv.org/abs/2206.02410) studies state approximation under sparse communication, including protocols that control approximation error.

These papers already cover sparse and adaptive feedback broadly. A plausible
paper direction is a **specific** latency objective and message allocator for
size-variable API requests: report selectively when predicted remaining work
or the risk of an idle worker being misclassified is high, then compare against
published sparse-feedback baselines at the same measured message rate.
Any novelty claim needs a more complete literature check and stronger evidence.

## Extended study

`src/sim_full.cpp` adds the policy families and design variants in the proposal:
JIQ and rate-limited idle tokens; full and sampled record insert; the paper's
time-based rule; four periodic timing models; fixed or random tie breaking;
always-go-left; age correction; Least-Loaded-Total, Least-Loaded-Updated and
no-report predicted work; completion-count, MSR departure-triggered and MSR
error-triggered reporting; and an exploratory predicted-work error trigger.
It generates exponential, lognormal and bounded-Pareto service times. The two
heavy-tailed families are normalized to mean one and parameterized by
`SCV ∈ {1,4,16,64}`. Predictions can be exact, uniform within an `alpha`
fraction of the true size, or exponentially distributed with that mean.

Arrivals, sizes, predictions and routing draws have **separate random streams**.
Changing the prediction model therefore preserves the arrival times, service
sizes and routing draws for each seed. Each run records mean and p99 response
time, actual messages per job, routing regret among examined workers and all
workers, tie rate, estimate error and early/late queue occupancy. The summary
flags settings with substantial queue growth. A flag means latency estimates
need longer runs and should not be treated as settled.

```sh
c++ -std=c++20 -O3 tests/validate.cpp -o /tmp/cs224_validate
/tmp/cs224_validate
python3 scripts/run_full.py --mode fig4 --output results/full/fig4_exact
python3 scripts/run_full.py --mode exponential --output results/full/exponential_all
python3 scripts/run_full.py --mode sparse --output results/full/sparse_all
python3 scripts/run_full.py --mode heavy --output results/full/heavy_all
python3 scripts/run_full.py --mode heavy_sparse --output results/full/heavy_sparse_all
python3 scripts/run_full.py --mode variants --output results/full/variants
python3 scripts/run_multi.py --output results/full/multi
python3 scripts/mean_field.py --output results/full/mean_field.csv
python3 scripts/calibrate_trigger.py --budget 0.25 \
  --output results/full/trigger_calibration_lognormal16_exp.csv
python3 tests/validate_multi.py
python3 scripts/frontier.py results/full/exponential_all/summary.csv \
  results/full/sparse_all/summary.csv \
  --output results/full/frontier_exponential.csv
python3 scripts/frontier.py results/full/heavy_all/summary.csv \
  results/full/heavy_sparse_all/summary.csv \
  --output results/full/frontier_heavy.csv
python3 scripts/compare_horizons.py --base results/full/*_all/summary.csv \
  --doubled results/full/doubled/*/summary.csv \
  --output results/full/horizon_doubling.csv
```

`frontier.py` lists, for each setting, the rules that no other rule beats at
equal or lower measured message cost. `compare_horizons.py` checks every grid
cell against a rerun with twice the horizon and warm-up (rerun one cell with
`run_full.py --case i --horizon 2H --warm 2W`). `run_full.py --render-only`
redraws plots from an existing `summary.csv`.

The saved `*_all` folders were assembled from per-case runs with
`scripts/merge_runs.py`; the direct commands above regenerate the same
manifests in one process. The exponential manifest uses 20,000/4,000 for
`λ=0.95` and 8,000/800 for the other loads. The separate sparse-feedback
manifest uses 8,000/800 at every load.

The completed proposal-gap studies are saved separately so the historical
results remain available:

```sh
python3 scripts/run_full.py --mode heavy --full-grid --workers 12 --no-plots \
  --output results/full/heavy_full_grid
python3 scripts/run_full.py --mode lsq --workers 2 --output results/full/lsq_faithful
python3 scripts/run_full.py --mode ties --workers 2 --output results/full/ties_large
python3 scripts/investigate_growth.py --base results/full/heavy_full_grid \
  --output results/full/growth_followup --workers 12
python3 scripts/summarize_gaps.py
python3 tests/validate_driver.py
python3 tests/validate_legacy.py
```

Each output includes `seed_results.csv` and `summary.csv`. The full heavy grid
has **144 workload settings × 41 policy configurations × 10 seeds = 59,040
per-seed rows**, including faithful LSQ-Sample(1) and (2). Its horizon is
10,000 total time units with the first 2,000 discarded. The separate MSR heavy
suite still covers only `N=32, λ=0.9`; it was not silently extended.
The LSQ suite compares `d=1,2,4`, the old approximation, fresh two-choice and
periodic reports at the same nominal costs across all six exponential
settings. The tie suite covers `T=10,20,50,100,200,500,1000`, fixed and random
ties, and round robin, with 50,000 total time units and 10,000 warm-up.

The driver checkpoints each completed simulation; use `--resume` with the
same manifest and code to continue an interrupted run. Regenerate saved
studies in a new output folder, or resume an existing local checkpoint.
Count-only simulations are reused across prediction labels because those
policies never read predictions; all per-seed rows remain in the output and
there is no reuse across seeds. `manifest.json` records the command and code/
manifest fingerprint. Local `checkpoint.csv` journals and compiled binaries
are reconstructable and excluded from Git. Final CSVs are committed.

`investigate_growth.py` extends **every baseline growth-flagged cell** to
20,000/4,000 and 40,000/8,000 total/warm-up time units, preserving ten seeds
at each duration. Its `comparisons.csv` distinguishes persistent queue flags
from latency interval changes. `growth_unresolved` means the last two
runs show growth or fail the latency overlap check; these are transient
diagnostics, not stationary latency estimates. Baseline growth points are
excluded from the new latency plots and frontiers. An absent flag does not
prove convergence. This earlier targeted study is superseded by the complete
final duration audit for current latency comparisons.

[Proposal fidelity assessment](docs/proposal_fidelity.md) distinguishes completed
coverage from the duration outcomes and replication limits.
[Protocol fidelity](docs/protocol_fidelity.md) gives the paper-to-code audit.
`--policy lsq_sample_d --sample-d d` samples **d distinct workers after routing**
on every arrival, without age correction. It charges exactly **d requests + d
replies = 2d messages/job**. The CSV exposes `probe_requests`, `probe_replies`,
and `status_messages` and checks their sum. The legacy `lsq_sample` is labeled
**lsq_prob_one** in historical plots: it probes at most one worker, with probability
`sample_prob`, before routing, for approximately `2p` messages/job. The two
models are evaluated separately; sparse-budget results from the approximation
are not attributed to faithful LSQ-Sample(d).

The historical `pull` policy, excluded from final comparisons, is labeled
**pull_suppressed**, a suppressed
idle-token variant with capacity N. It stops an idle worker's clock after
advertising it. The cited RCPB policy continues sending idle reminders, counting
even duplicates or messages discarded for lack of token memory. Saved pull
message costs and frontier statements in the historical archives apply only
to the suppression variant. The current published-pull results use
`pull_rcpb` and `pull_rcpb_c1`.

All modes use ten paired seeds by default. `heavy` covers both distributions,
four SCVs and three prediction models at `N=32, λ=0.9`; add `--full-grid` to
repeat it over the six `N,λ` settings in the exponential study. Use
`--case`, `--horizon` and `--warm` to run or extend one setting. `fig4` defaults
to the original paper's 50,000-unit run with 5,000-unit warm-up. To check p99
run-length sensitivity, use `scripts/check_convergence.py`.

See [prior art and claim boundaries](docs/literature_and_novelty.md) before
describing any policy as new. In particular, the original completion-count
trigger is a published sparse-communication baseline.

[Extended results and limitations](docs/extended_findings.md) summarize the
finished grids, the held-out calibration, the multiple-dispatcher study, and
the mean-field RI-2 approximation. The exploratory work-error trigger loses
to periodic work reports in the tested noisy lognormal setting.

The earlier proposal-gap tables and figures were generated from the CSVs by
`scripts/summarize_gaps.py` into `docs/gap_results.tex`, `docs/figures/`, and
`results/full/proposal_gaps/`. Paired fixed-tie minus round-robin differences
and their intervals are in `proposal_gaps/ties_paired.csv`. Worker service
means and maxima are preserved per seed for growth diagnosis. The
historical tables retain their original saved runs. The current report uses
`build_final_results.py` and duration-reviewed summaries, as described above.
