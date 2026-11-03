# Load balancing on a message budget

CS2242 project by Aengus McGuinness. The application is a latency-sensitive API
service with one dispatcher and identical FIFO worker replicas. A request has a
service requirement and must be placed immediately. The dispatcher observes its
own placements, but worker completions are invisible unless a worker reports.
The objective is to reduce client response time subject to a status-message budget.

This repository is a **first reproducible baseline**, not the complete proposal.
It implements exponential service only. The proposal also calls for idle-message
policies, workload heterogeneity, size predictions, and more parameter settings.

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
record-insert policies. The paper's time-based rule is still absent. The longer
run in `results/figure4_exact_duration` matches its stated 50,000 time units
and 5,000-unit warm-up.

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

