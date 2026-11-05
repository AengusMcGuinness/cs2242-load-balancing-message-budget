# Diagnostic definitions and measurement windows

Routing regret uses true remaining work before assignment. `regret_all` compares
the selected worker with the best worker in the entire pool. `regret_examined`
compares with the best among eligible routing candidates. Both are averages over
measured arrivals after warm-up. Evaluator observations do not influence routing.

The historical `estimate_error` is mean absolute predicted-work error at the
**selected worker**, before its assignment, on measured arrivals. It is not an
average over every worker. It is zero as a placeholder when work estimates are
not used; this does not mean a count-only policy has perfect work information.

The historical `tie_rate` divides the simulator's policy-specific tie counter
by **all** arrivals, including warm-up. Score-based choices count multiple
minimum-score entries, including repeated samples of the same worker. The
time-based rule counts choices from multiple eligible workers. Direct idle-token
choices do not increment this legacy counter. It is not a uniform cross-policy
measure of distinct-worker score ties. Historical CSVs preserve it for continuity.

The optional `Diagnostics` observer and `src/diagnostics.cpp` add separate measures:

- `distinct_score_tie_rate`: measured score decisions with at least two distinct
  minimum-score workers, divided by measured score decisions. Both routing and
  observer use the implementation's 1e-10 score equality tolerance. The summary
  is blank for policies with no score-based decisions.
- `uniform_multiple_rate`: measured arrivals choosing uniformly from more than
  one distinct eligible worker, divided by all measured arrivals. This describes
  idle-token and time-based uniform choices separately from score ties.
- `mean_error` in overall work-policy rows: absolute error averaged over every
  worker at every measured arrival, then averaged over arrivals. This includes
  idle workers and is not conditioned on the destination.
- Age profiles group worker observations by time since the last actual report:
  [0,1), [1,2), [2,5), [5,10), [10,20), [20,50), and [50,infinity). Assignment
  bookkeeping does not reset report age. Policies without reports age from zero.

`diagnostics_final/per_seed.csv` preserves observations from ten seeds for each
illustrative configuration. Non-work overall rows use zero placeholders for
work error; `summary.csv` marks those fields blank. Summary error intervals use
seed-level means (and the number of seeds present in each age band), not worker
observations as independent samples. These fixed-window profiles are descriptive;
they do not establish stationary error distributions or causation. The published
latency comparisons instead follow the separate duration audit.

The auxiliary `service_mean` and `service_max` columns cover all generated
arrivals through the total horizon, including warm-up. `jobs` counts measured
arrivals only. The saved nominal-load-times-service-mean diagnostic is a proxy,
not an exact measurement of realized offered work per unit time.
