# Prior art and claim boundaries

The implementation should be read as a comparison of known communication
protocols plus an exploratory predicted-work trigger. It does not presently
establish a new load-balancing algorithm or theorem.

| Code | Closest published protocol | Interpretation |
| --- | --- | --- |
| `record_insert`, synchronous periodic | [Mitzenmacher (2000)](https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf); [van der Boor et al. (2019)](https://arxiv.org/html/1903.02337v1) SUJSQ-det | Assignment counts are inserted; all workers report at fixed intervals. |
| `record_insert`, staggered periodic | van der Boor et al. AUJSQ-det | Fixed worker offsets; same mean report rate. |
| `record_insert`, `sync_exp` or `async_exp` | van der Boor et al. SUJSQ-exp or AUJSQ-exp | Exponential report clocks with mean interval `T`. |
| `count_report` | [Mendelson and Kuang (2024)](https://arxiv.org/html/2206.02410v2) DT-x / ET-x with the basic approximation | Every `K` actual departures prompts a true queue-count report. The dispatcher increments on arrivals and emulates no departures. |
| `msr_dt` | Mendelson and Kuang DT-x with MSR | The dispatcher emulates service time 1 for each job and receives a report every `K` actual departures. |
| `msr_et` | Mendelson and Kuang ET-x with MSR | A worker repeats the dispatcher's emulation and reports when absolute queue-count error reaches `K`. |
| `ll_total` | [Mitzenmacher and Dell'Amico (2022)](https://arxiv.org/abs/1905.12155) Least-Loaded-Total plus periodic rebuilds | Estimated remaining work decays with time; a report rebuilds the estimate from predicted sizes of jobs still queued. |
| `ll_updated` | Mitzenmacher and Dell'Amico Least-Loaded-Updated | Every completion refreshes predicted remaining work. |
| `ll_error` | Related to ET-x, but error is in predicted remaining work | A worker reports when its predicted-work reconstruction differs from the dispatcher's by a threshold. This requires a worker to mirror the dispatcher's state. Novelty is **unresolved**. |

The original proposal called a JIQ plus record-insert fallback "new". Related
work in sparse communication, pull policies and state approximation is broad;
that claim should not appear in a final paper without a focused literature
search. The same applies to the predicted-work trigger. The current goal is to
measure its performance fairly against the published baselines above at equal
*actual* messages per arriving job.

The `pull` policy here is a concrete rate-limited idle-token model: while idle
and unadvertised, each worker waits on an exponential clock with rate
`--pull-rate` to send a token. It is motivated by
[Gamarnik, Tsitsiklis and Zubeldia (2018)](https://arxiv.org/abs/1709.04102),
but its finite-system details should be checked before claiming an exact
replication of that paper's implementation.
