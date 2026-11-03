# Research note · 2026-11-02

## Application and metric

Route requests for a latency-sensitive API among identical FIFO worker replicas.
The dispatcher knows assignments but needs status messages to learn completions.
Mean response time and p99 response time represent user latency; worker reports
per arriving request represent control-plane cost. This is a deliberately narrow
model. An eventual application study should measure real request-size variation,
network delay, and non-identical workers instead of presenting the exponential
model as realistic production performance.

## First heuristic and a small invariant

In `count_report`, worker `i` sends its true queue length after every `K`
completions. The dispatcher increments its estimate on each assignment. Let
`B_i` be the dispatcher estimate and `Q_i` the true count immediately after an
event. Initially both are zero. An assignment increments both; an unreported
completion decrements only `Q_i`; a report resets `B_i=Q_i`. Therefore

`B_i - Q_i = C_i`, where `C_i` is completions since the last report, and
`0 <= B_i-Q_i <= K-1`.

This deterministic bound is simple and likely follows from existing state
approximation ideas. It is **not** a new theorem claim. It provides a clean
starting point for asking how queue-estimation error affects routing regret.

The first sweep shows a crossover. At `K=3` and matched `T≈3.33`, the
completion trigger improves mean and p99 latency. At `K=9` and `T=10`, it is
worse. A possible explanation is that periodic updates are more useful when
feedback is very scarce because they clear old estimates for all workers at
once. This mechanism needs direct measurement of estimate error and wrong
routing choices before it is stated as a finding.

## Next experiments

1. Implement the paper's time-based policy and compare all Figure 4 curves at
   its stated settings. Avoid calling the current plot a full reproduction.
2. Add idle notifications and the sparse-feedback baselines in van der Boor et
   al. (2019) and Mendelson and Kuang (2024). Match actual message counts.
3. Repeat the crossover at `lambda` 0.7 and 0.95, and `N` 32; check whether
   finite-size or utilization changes the result.
4. Add lognormal sizes and noisy service predictions. Test a report trigger
   based on **predicted remaining work error** for API request routing, with
   a budget mechanism that can be calibrated independently of the test seeds.
5. Record the selected worker's true remaining work and the best available
   worker's work at each dispatch. This distinguishes a better estimate from
   luck in the final response-time plot.

Read these before claiming novelty:

- https://arxiv.org/abs/1903.02337
- https://arxiv.org/abs/2206.02410
- https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf

