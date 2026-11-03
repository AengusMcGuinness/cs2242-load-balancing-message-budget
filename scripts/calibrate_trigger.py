#!/usr/bin/env python3
"""Choose an error-trigger threshold on pilot seeds, then evaluate held-out seeds."""
import argparse
import csv
import math
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THRESHOLDS = (0, .25, .5, 1, 2, 4, 8, 16, 32)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dist", choices=("lognormal", "bounded_pareto"), default="lognormal")
    p.add_argument("--scv", type=float, default=16)
    p.add_argument("--prediction", choices=("alpha", "exp"), default="exp")
    p.add_argument("--lambda", dest="lam", type=float, default=.9)
    p.add_argument("--n", type=int, default=32)
    p.add_argument("--budget", type=float, default=.25)
    p.add_argument("--pilot-seeds", type=int, default=5)
    p.add_argument("--test-seeds", type=int, default=10)
    p.add_argument("--horizon", type=float, default=16000)
    p.add_argument("--warm", type=float, default=3200)
    p.add_argument("--output", type=Path, default=ROOT / "results/full/trigger_calibration.csv")
    a = p.parse_args()
    if a.budget <= 0 or a.budget > 1 or a.pilot_seeds < 1 or a.test_seeds < 2:
        p.error("budget must be in (0,1], with at least one pilot and two test seeds")
    a.output.parent.mkdir(parents=True, exist_ok=True)
    binary = a.output.parent / "sim_full"
    subprocess.run(["c++", "-std=c++20", "-O3", str(ROOT / "src/sim_full.cpp"),
                    "-o", str(binary)], check=True)

    def run(policy, seed, threshold=0, interval=10):
        cmd = [str(binary), "--policy", policy, "--n", str(a.n), "--lambda", str(a.lam),
               "--dist", a.dist, "--scv", str(a.scv), "--prediction", a.prediction,
               "--error-threshold", str(threshold), "--interval", str(interval),
               "--horizon", str(a.horizon), "--warm", str(a.warm), "--seed", str(seed)]
        vals = next(csv.reader([subprocess.check_output(cmd, text=True).strip()]))
        return dict(messages_per_job=float(vals[20]), mean=float(vals[21]), p99=float(vals[22]),
                    regret=float(vals[23]), early_queue=float(vals[27]),
                    late_queue=float(vals[28]))

    pilot = {threshold: statistics.mean(run("ll_error", seed, threshold)["messages_per_job"]
              for seed in range(1, a.pilot_seeds + 1)) for threshold in THRESHOLDS}
    feasible = [t for t in THRESHOLDS if pilot[t] <= a.budget]
    # Choose the highest pilot reporting rate within the requested message cap.
    chosen = max(feasible, key=lambda t: pilot[t]) if feasible else max(THRESHOLDS)
    print(f"Pilot selected threshold {chosen:g}: {pilot[chosen]:.4f} reports/job "
          f"for target {a.budget:.4f}", flush=True)
    test_seeds = range(a.pilot_seeds + 1, a.pilot_seeds + a.test_seeds + 1)
    policies = (("ll_error", chosen, 10),
                ("ll_total", 0, 1 / (a.lam * a.budget)),
                ("ll_none", 0, 10), ("ll_updated", 0, 10))
    rows = []
    for policy, threshold, interval in policies:
        per_seed = [run(policy, seed, threshold, interval) for seed in test_seeds]
        row = dict(policy=policy, threshold=threshold, interval=interval,
                   target_budget=a.budget, pilot_rate=pilot[chosen] if policy == "ll_error" else "",
                   pilot_seeds=a.pilot_seeds, test_seeds=a.test_seeds,
                   dist=a.dist, scv=a.scv, prediction=a.prediction,
                   n=a.n, lam=a.lam, horizon=a.horizon, warm=a.warm)
        for metric in per_seed[0]:
            vals = [x[metric] for x in per_seed]
            row[metric] = statistics.mean(vals)
            row[metric + "_se"] = statistics.stdev(vals) / math.sqrt(len(vals))
        row["queue_growth_flag"] = int(row["late_queue"] > 1.2 * row["early_queue"] + .2)
        rows.append(row)
        print(f"{policy}: {row['messages_per_job']:.4f} reports/job, "
              f"mean {row['mean']:.3f}, p99 {row['p99']:.3f}", flush=True)
    with a.output.open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys()); writer.writeheader(); writer.writerows(rows)


if __name__ == "__main__":
    main()
