#!/usr/bin/env python3
"""Compare local estimates when jobs arrive through several dispatchers."""
import argparse
import csv
import math
import os
import statistics
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("policy dispatchers n lambda interval horizon warm seed dist scv jobs messages "
          "messages_per_job mean p99 early_queue late_queue").split()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=10)
    p.add_argument("--n", type=int, default=32)
    p.add_argument("--lambda", dest="lam", type=float, default=.9)
    p.add_argument("--horizon", type=float, default=8000)
    p.add_argument("--warm", type=float, default=800)
    p.add_argument("--output", type=Path, default=ROOT / "results/full/multi")
    a = p.parse_args()
    if a.seeds < 2: p.error("At least two seeds are needed for error bars")
    a.output.mkdir(parents=True, exist_ok=True)
    binary = a.output / "sim_multi"
    subprocess.run(["c++", "-std=c++20", "-O3", "-Wall", "-Wextra", "-pedantic",
                    str(ROOT / "src/sim_multi.cpp"), "-o", str(binary)], check=True)
    rows = []
    for seed in range(1, a.seeds + 1):
        for dispatchers in (1, 2, 4, 8):
            specifications = [(policy, 10, "fixed") for policy in
                              ("random", "fresh2", "local_sample2")]
            for target in (.1, .5):
                interval = dispatchers / (a.lam * target)
                specifications += [(policy, interval, str(target)) for policy in
                                   ("local_ri2", "local_ri_all")]
            for policy, interval, target in specifications:
                cmd = [str(binary), "--policy", policy, "--dispatchers", str(dispatchers),
                       "--n", str(a.n), "--lambda", str(a.lam), "--horizon", str(a.horizon),
                       "--warm", str(a.warm), "--interval", str(interval), "--seed", str(seed)]
                values = next(csv.reader([subprocess.check_output(cmd, text=True).strip()]))
                row = dict(zip(FIELDS, values)); row["target_budget"] = target
                rows.append(row)
        print(f"Completed paired seed {seed}/{a.seeds}", flush=True)
    with (a.output / "per_seed.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    groups = defaultdict(list)
    for row in rows:
        groups[(row["policy"], row["dispatchers"], row["target_budget"])].append(row)
    summary = []
    for (policy, dispatchers, target), group in groups.items():
        item = dict(policy=policy, dispatchers=int(dispatchers), target_budget=target,
                    n=a.n, lam=a.lam, horizon=a.horizon, warm=a.warm, seeds=len(group))
        for metric in ("messages_per_job", "mean", "p99", "early_queue", "late_queue"):
            values = [float(r[metric]) for r in group]
            item[metric] = statistics.mean(values)
            item[metric + "_se"] = statistics.stdev(values) / math.sqrt(len(values))
        item["queue_growth_flag"] = int(item["late_queue"] >
                                        1.2 * item["early_queue"] + .2)
        summary.append(item)
    with (a.output / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, summary[0].keys()); writer.writeheader(); writer.writerows(summary)
    os.environ.setdefault("MPLCONFIGDIR", str(a.output / ".mplconfig"))
    os.environ.setdefault("XDG_CACHE_HOME", str(a.output / ".cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for policy in ("local_ri2", "local_ri_all"):
        for target in ("0.1", "0.5"):
            series = sorted((r for r in summary if r["policy"] == policy and
                             r["target_budget"] == target), key=lambda r:r["dispatchers"])
            ax.errorbar([r["dispatchers"] for r in series], [r["mean"] for r in series],
                        yerr=[2.262 * r["mean_se"] for r in series],
                        marker="o", capsize=2, label=f"{policy}, {target} msg/job")
    ax.set(xlabel="Independent dispatchers", ylabel="Mean response time",
           title=f"Local count estimates, N={a.n}, λ={a.lam}")
    ax.set_xticks((1, 2, 4, 8)); ax.grid(alpha=.2); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(a.output / "multi_dispatcher.png", dpi=170)
    print(f"Saved {len(rows)} runs to {a.output}", flush=True)


if __name__ == "__main__": main()
