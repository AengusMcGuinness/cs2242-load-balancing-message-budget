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

The existing `--policy pull` is explicitly a **suppressed idle-token variant**:
its token capacity is N; only idle, unadvertised workers run a rate
`--pull-rate` clock. Sending a token stops that clock until the worker has
received and completed more work. Every transmitted token costs one message.
For c(N)=N, duplicate reminders would not change the stored token set, but
suppressing their transmission changes the measured communication budget.
With smaller memory, overflow behavior would also differ. Saved costs and
frontier conclusions for `pull` apply only to this variant, not the cited
RCPB policy. Heavy-tailed service is also outside that paper's exponential
service model. We retain the implementation and historical CSV policy IDs,
and label the variant in figures and the report.
