#!/usr/bin/env python3
"""Build the simulator, run common-seed comparisons, and save data and figures."""
import argparse
import csv
import math
import os
import statistics
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["policy", "n", "lambda", "horizon", "warm", "interval", "completions",
          "seed", "jobs", "messages", "messages_per_job", "mean", "p99"]
NUMBER_FIELDS = {"n": int, "lambda": float, "horizon": float, "warm": float,
                 "interval": float, "completions": int, "seed": int, "jobs": int,
                 "messages": int, "messages_per_job": float, "mean": float, "p99": float}


def compile_simulator(binary):
    subprocess.run(["c++", "-std=c++20", "-O3", "-Wall", "-Wextra", "-pedantic",
                    str(ROOT / "src/sim.cpp"), "-o", str(binary)], check=True)


def run_one(binary, base, seed, policy, interval=None, completions=None):
    command = [str(binary), "--n", str(base.n), "--lambda", str(base.lam),
               "--horizon", str(base.horizon), "--warm", str(base.warm),
               "--seed", str(seed), "--policy", policy]
    if interval is not None:
        command += ["--interval", str(interval)]
    if completions is not None:
        command += ["--completions", str(completions)]
    values = next(csv.reader([subprocess.check_output(command, text=True).strip()]))
    result = dict(zip(FIELDS, values))
    return {key: NUMBER_FIELDS.get(key, str)(value) for key, value in result.items()}


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["policy"], row["interval"] if row["policy"] in
                ("stale2", "record_insert") else 0,
                row["completions"] if row["policy"] == "count_report" else 0)].append(row)
    summary = []
    for (policy, interval, completions), group in sorted(groups.items()):
        item = {"policy": policy, "interval": interval, "completions": completions,
                "seeds": len(group)}
        for metric in ("messages_per_job", "mean", "p99"):
            values = [row[metric] for row in group]
            item[metric] = statistics.mean(values)
            item[metric + "_se"] = statistics.stdev(values) / math.sqrt(len(values))
        summary.append(item)
    return summary


def plot(summary, output, mode, n, lam):
    os.environ.setdefault("MPLCONFIGDIR", str(output / ".mplconfig"))
    os.environ.setdefault("XDG_CACHE_HOME", str(output / ".cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def series(policy):
        return [r for r in summary if r["policy"] == policy]

    def margin(row, metric):
        # Two-sided 95% t critical values for the standard run sizes.
        critical = {5: 2.776, 10: 2.262}.get(row["seeds"], 1.96)
        return critical * row[metric + "_se"]

    fig, ax = plt.subplots(figsize=(7, 4.6))
    for policy, label, color in (("stale2", "Two choices on stale board", "#ca582c"),
                                 ("record_insert", "Record insert", "#287aa6")):
        rows = series(policy)
        ax.errorbar([r["interval"] for r in rows], [r["mean"] for r in rows],
                    yerr=[margin(r, "mean") for r in rows], label=label,
                    color=color, marker="o", capsize=2)
    for policy, label, color in (("random", "One random choice", "#777777"),
                                 ("round_robin", "Round robin", "#72a05b")):
        value = series(policy)[0]["mean"]
        ax.axhline(value, label=label, color=color, linestyle="--")
    ax.set(xlabel="Synchronous report interval T", ylabel="Mean response time",
           title=f"Partial reproduction of Mitzenmacher Figure 4\nN={n}, λ={lam}, Exp(1) service")
    ax.set_xlim(0, 26)
    ax.legend(fontsize=8)
    ax.grid(alpha=.2)
    fig.tight_layout()
    fig.savefig(output / "figure4_partial.png", dpi=180)
    plt.close(fig)

    if mode == "fig4":
        return

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.3))
    for ax, metric, ylabel in zip(axes, ("mean", "p99"),
                                   ("Mean response time", "p99 response time")):
        for policy, label, color in (("record_insert", "Periodic record insert", "#287aa6"),
                                     ("count_report", "Every K completions", "#ca582c")):
            rows = series(policy)
            ax.errorbar([r["messages_per_job"] for r in rows], [r[metric] for r in rows],
                        yerr=[margin(r, metric) for r in rows],
                        marker="o", label=label, color=color, capsize=2)
        ax.set(xscale="log", xlabel="Reports per arriving job", ylabel=ylabel)
        ax.grid(alpha=.2)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"Reporting budget tradeoff · N={n}, λ={lam}, Exp(1) service")
    fig.tight_layout()
    fig.savefig(output / "message_budget.png", dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=100)
    parser.add_argument("--lam", type=float, default=0.9)
    parser.add_argument("--horizon", type=float, default=4000)
    parser.add_argument("--warm", type=float, default=400)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--output", type=Path, default=ROOT / "results")
    parser.add_argument("--mode", choices=("all", "fig4"), default="all")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    binary = args.output / "sim"
    compile_simulator(binary)
    periods = sorted({0.25, 1, 2, 5, 10, 15, 20, 25} |
                     {k / args.lam for k in (2, 3, 5, 9, 18, 36)})
    rows = []
    for seed in range(1, args.seeds + 1):
        for policy in (("random", "round_robin", "fresh2") if args.mode == "all"
                       else ("random", "round_robin")):
            rows.append(run_one(binary, args, seed, policy))
        for t in periods:
            for policy in ("stale2", "record_insert"):
                rows.append(run_one(binary, args, seed, policy, interval=t))
        if args.mode == "all":
            for k in (2, 3, 5, 9, 18, 36):
                rows.append(run_one(binary, args, seed, "count_report", completions=k))
        print(f"seed {seed}/{args.seeds}", flush=True)
    with (args.output / "seed_results.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    summary = summarize(rows)
    columns = ["policy", "interval", "completions", "seeds", "messages_per_job",
               "messages_per_job_se", "mean", "mean_se", "p99", "p99_se"]
    with (args.output / "summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, columns)
        writer.writeheader()
        writer.writerows(summary)
    plot(summary, args.output, args.mode, args.n, args.lam)
    checks = [("random", 1 / (1 - args.lam))]
    if args.mode == "all" and args.n == 100 and args.lam == 0.9:
        checks.append(("fresh2", 2.61))
    for policy, value in checks:
        observed = next(r["mean"] for r in summary if r["policy"] == policy)
        print(f"validation {policy}: observed {observed:.3f}, reference {value:.3f}")
    print(f"Saved {len(rows)} runs to {args.output}")


if __name__ == "__main__":
    main()
