# Protocol fidelity and message accounting

Checked against the cited papers on November 4, 2026. This is a
single-dispatcher, continuous-time specialization with immediate messages;
it does not reproduce the LSQ paper's slotted, heterogeneous, multi-dispatcher
experiment or transfer its theorem to this simulator.

## LSQ-Sample(d)

[Vargaftik, Keslassy and Orda, Algorithm 1 and Sections III–V](https://arxiv.org/html/2003.02368v2#S5.SS1)
route using the local minimum, increment on assignment, and refresh a uniform
sample of **d distinct** queues at the end of a slot containing arrivals.
The state-update convention places refresh after arrivals and departures.

`--policy lsq_sample_d --sample-d d` implements that order for one arrival
at a time: process earlier completions, route using the existing board,
increment the destination, then sample and refresh. Sampling occurs on every
arrival. No age correction or implicit service emulation is used. A separate
sampling stream preserves arrivals, sizes, prediction noise and routing draws.

Each sampled worker costs one request and one reply: exactly **2d messages
per measured arrival**, including d=N. Assignment bookkeeping is free.
The CSV reports `probe_requests`, `probe_replies`, and `status_messages`, and
checks their sum against `messages`.

The old `--policy lsq_sample --sample-prob p` is retained for reproducibility.
Plots call it **lsq_prob_one**: it refreshes one worker *before* routing with
probability p, costing approximately 2p messages/job. It cannot represent d>1
or the paper's update order. Matching a sparse periodic budget by choosing
p=1/(2 lambda T) is a throttled approximation, not faithful LSQ-Sample(d).
Unthrottled integer d>=1 therefore has no sub-two-message operating point
under this accounting. The LSQ suite includes periodic reports at the same
nominal 2d cost and records the realized costs.

## Rate-limited pull

[Gamarnik, Tsitsiklis and Zubeldia, Section 3.2.1](https://arxiv.org/html/1709.04102v1#S3.SS2.SSS1)
lets every idle server send Poisson reminders at rate mu, even when its token
is already stored. The dispatcher retains at most c(N) distinct tokens;
duplicate or overflow messages are discarded after transmission. Routing
consumes a uniformly selected token, or chooses a uniform worker if none exists.

`--policy pull_rcpb` now implements the published finite-system protocol
with logical token capacity N; `--policy pull_rcpb_c1` uses capacity one.
Every idle worker keeps its Poisson reminder clock, whether advertised or
not. Each transmission is charged before duplicate or full-memory discard.
An assignment invalidates that worker's idle clock; a new clock starts when
it becomes idle again. Token selection and empty-memory fallback are uniform.
The capacity bound concerns stored identities, not measured C++ heap usage.

The `pull_published` study covers all six exponential settings at rates
0.1, 0.5, 2, 10 and 20, and the 48 distinct heavy-tailed settings at rates
0.1, 0.5 and 2, for both capacities. Heavy-tailed service is an extension of
the paper's exponential model; no asymptotic theorem is claimed. Tests charge
duplicate and overflow reminders, check the zero-rate boundary, and compare
stable exponential message rates with mu(1-lambda)/lambda per arrival.

The historical `--policy pull` remains a **suppressed idle-token variant**:
it stops an idle worker's clock after advertising it and has capacity N.
Its archived costs cannot substitute for the published protocol's costs.
New comparisons use the published implementation and measured messages.
