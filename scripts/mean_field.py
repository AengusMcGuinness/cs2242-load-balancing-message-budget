#!/usr/bin/env python3
"""Mean-field ODE for periodic stale two-choice and two-worker record insert.

The state p[q,b] is the fraction of workers with true queue q and dispatcher
board count b. Exponential service gives unit-rate q -> q-1 transitions.
Two independent board samples choose a worker with board b at relative rate
2*Pr(B>b)+Pr(B=b). RI-2 increments b on assignment; stale two-choice does not.
At a synchronous update p[q,b] is reset to p[q,q]. This is an infinite-worker
independence approximation with a truncated state space, not a finite-N identity.
"""
import argparse
import csv
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def derivative(p, lam, record_insert):
    board = p.sum(axis=0)
    higher = np.cumsum(board[::-1])[::-1] - board
    arrival = lam * p * (2 * higher + board)[None, :]
    d = -arrival
    if record_insert:
        d[1:, 1:] += arrival[:-1, :-1]
    else:
        d[1:, :] += arrival[:-1, :]
    d[1:, :] -= p[1:, :]
    d[:-1, :] += p[1:, :]
    return d


def cycle(p, lam, interval, step, record_insert):
    steps = math.ceil(interval / step)
    dt = interval / steps
    queue_integral = 0.
    q = np.arange(p.shape[0])
    for _ in range(steps):
        before = q @ p.sum(axis=1)
        k1 = derivative(p, lam, record_insert)
        k2 = derivative(p + dt * k1 / 2, lam, record_insert)
        k3 = derivative(p + dt * k2 / 2, lam, record_insert)
        k4 = derivative(p + dt * k3, lam, record_insert)
        p = p + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        after = q @ p.sum(axis=1)
        queue_integral += dt * (before + after) / 2
    if p[-1, :].sum() > 1e-8 or p[:, -1].sum() > 1e-8:
        raise RuntimeError("State-space boundary has material probability; increase --max-queue")
    if abs(p.sum() - 1) > 1e-7 or p.min() < -1e-8:
        raise RuntimeError("ODE integration lost mass or positivity; reduce --step")
    snapshot = np.zeros_like(p)
    snapshot[q, q] = p.sum(axis=1)
    return snapshot, queue_integral / interval


def solve(lam, interval, step, max_queue, record_insert, max_cycles=250, tol=1e-8):
    p = np.zeros((max_queue + 1, max_queue + 1))
    p[0, 0] = 1
    for cycle_number in range(1, max_cycles + 1):
        nxt, average_q = cycle(p, lam, interval, step, record_insert)
        change = np.max(np.abs(nxt - p))
        p = nxt
        if change < tol:
            return average_q / lam, cycle_number, change
    return average_q / lam, max_cycles, change


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--lambda", dest="lam", type=float, default=.9)
    p.add_argument("--intervals", type=float, nargs="+", default=[2, 5, 10, 15, 20, 25])
    p.add_argument("--step", type=float, default=.1)
    p.add_argument("--max-queue", type=int, default=100)
    p.add_argument("--output", type=Path, default=ROOT / "results/full/mean_field.csv")
    a = p.parse_args()
    if not 0 < a.lam < 1 or a.step <= 0 or a.max_queue < 10:
        p.error("Require 0 < lambda < 1, positive step, and max-queue >= 10")
    rows = []
    for policy, record_insert in (("stale2", False), ("ri2", True)):
        for interval in a.intervals:
            mean, cycles, residual = solve(a.lam, interval, a.step,
                                           a.max_queue, record_insert)
            rows.append(dict(policy=policy, interval=interval, lam=a.lam,
                             mean_response=mean, cycles=cycles,
                             convergence_residual=residual, max_queue=a.max_queue,
                             step=a.step))
            print(f"{policy} T={interval:g}: mean response {mean:.4f}; "
                  f"{cycles} cycles, residual {residual:.2g}", flush=True)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys()); writer.writeheader(); writer.writerows(rows)


if __name__ == "__main__": main()
