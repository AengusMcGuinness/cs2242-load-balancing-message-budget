#!/usr/bin/env python3
"""Double run lengths and compare p99 across paired seeds."""
import argparse
import csv
import math
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--policy", default="ll_total")
    p.add_argument("--dist", default="lognormal")
    p.add_argument("--scv", type=float, default=16)
    p.add_argument("--prediction", default="exp")
    p.add_argument("--n", type=int, default=32)
    p.add_argument("--lambda", dest="lam", type=float, default=.9)
    p.add_argument("--interval", type=float, default=2)
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--start", type=float, default=4000)
    p.add_argument("--max-horizon", type=float, default=32000)
    p.add_argument("--output", type=Path, default=ROOT / "results/full/convergence.csv")
    a = p.parse_args()
    binary = a.output.parent / "sim_full"
    binary.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["c++", "-std=c++20", "-O3", str(ROOT / "src/sim_full.cpp"),
                    "-o", str(binary)], check=True)
    rows = []
    previous = None
    horizon = a.start
    while horizon <= a.max_horizon:
        values = []
        early = []
        late = []
        for seed in range(1, a.seeds + 1):
            output = subprocess.check_output([str(binary), "--policy", a.policy,
                "--dist", a.dist, "--scv", str(a.scv), "--prediction", a.prediction,
                "--n", str(a.n), "--lambda", str(a.lam), "--interval", str(a.interval),
                "--horizon", str(horizon), "--warm", str(horizon * .2),
                "--seed", str(seed)], text=True).strip()
            data = output.split(",")
            values.append(float(data[22]))  # p99
            early.append(float(data[27])); late.append(float(data[28]))
        mean = statistics.mean(values)
        se = statistics.stdev(values) / math.sqrt(a.seeds)
        halfwidth = 2.262 * se if a.seeds == 10 else 1.96 * se
        delta = abs(mean - statistics.mean(previous)) if previous else float("nan")
        early_mean, late_mean = statistics.mean(early), statistics.mean(late)
        queue_settled = late_mean <= 1.2 * early_mean + .2
        stable = (previous is not None and delta <= halfwidth + previous_halfwidth
                  and queue_settled)
        row = dict(policy=a.policy, dist=a.dist, scv=a.scv, prediction=a.prediction,
                   n=a.n, lam=a.lam, horizon=horizon, seeds=a.seeds,
                   p99=mean, p99_halfwidth=halfwidth, change_from_previous=delta,
                   ci_overlap=int(previous is not None and
                                  delta <= halfwidth + previous_halfwidth),
                   queue_settled=int(queue_settled), early_queue=early_mean,
                   late_queue=late_mean)
        rows.append(row)
        print(f"horizon={horizon:g}: p99={mean:.3f} ± {halfwidth:.3f}, "
              f"settled={stable}, queue first/last={early_mean:.2f}/{late_mean:.2f}",
              flush=True)
        if stable: break
        previous, previous_halfwidth = values, halfwidth
        horizon *= 2
    with a.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys())
        writer.writeheader(); writer.writerows(rows)


if __name__ == "__main__": main()
