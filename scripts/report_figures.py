#!/usr/bin/env python3
"""Draw the report's message-budget figures from saved summaries.

Each figure combines the suites that share a setting (for example the
exponential grid and the sparse-feedback suite) and plots a curated set of
rules, so the frontier rules and the main baselines are visible together.
"""
import argparse
import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "results/full"
T95 = 2.262

# (label, filter, color, marker); colors follow rule families.
EXPONENTIAL = [
    ("Two stale choices", lambda r: r["policy"] == "stale2" and r["suite"] == "exponential", "#9e9e9e", "v"),
    ("Time-based", lambda r: r["policy"] == "time_based", "#bcbd22", "D"),
    ("Record insert", lambda r: r["policy"] == "record_insert" and r["timing"] == "sync"
     and r["suite"] == "exponential", "#2ca02c", "o"),
    ("Record insert, staggered", lambda r: r["policy"] == "record_insert"
     and r["timing"] == "staggered" and r["age_correct"] == "0", "#98df8a", "o"),
    ("Staggered, age corrected", lambda r: r["policy"] == "record_insert"
     and r["timing"] == "staggered" and r["age_correct"] == "1"
     and r["ties"] == "random", "#006d2c", "X"),
    ("One-worker probabilistic sampling", lambda r: r["policy"] == "lsq_sample" and r["suite"] == "exponential", "#8c564b", "s"),
    ("Every K completions", lambda r: r["policy"] == "count_report" and r["suite"] == "sparse", "#1f77b4", "^"),
    ("MSR-DT", lambda r: r["policy"] == "msr_dt", "#17becf", "<"),
    ("MSR-ET", lambda r: r["policy"] == "msr_et", "#d62728", ">"),
    ("Suppressed idle-token variant", lambda r: r["policy"] == "pull", "#ff9896", "x"),
    ("JIQ", lambda r: r["policy"] == "jiq", "#9467bd", "*"),
    ("JIQ + record insert", lambda r: r["policy"] == "jiq_ri", "#c5b0d5", "*"),
    ("Fresh two-choice", lambda r: r["policy"] == "fresh2", "#ff7f0e", "P"),
]
HEAVY = [
    ("Record insert", lambda r: r["policy"] == "record_insert", "#2ca02c", "o"),
    ("Every K completions", lambda r: r["policy"] == "count_report", "#1f77b4", "^"),
    ("MSR-DT", lambda r: r["policy"] == "msr_dt", "#17becf", "<"),
    ("MSR-ET", lambda r: r["policy"] == "msr_et", "#d62728", ">"),
    ("JIQ", lambda r: r["policy"] == "jiq", "#9467bd", "*"),
    ("JIQ + record insert", lambda r: r["policy"] == "jiq_ri", "#c5b0d5", "*"),
    ("Fresh two-choice", lambda r: r["policy"] == "fresh2", "#ff7f0e", "P"),
    ("LL-Total, periodic", lambda r: r["policy"] == "ll_total", "#e377c2", "s"),
    ("LL-Updated", lambda r: r["policy"] == "ll_updated", "#7f7f7f", "D"),
    ("Work-error trigger", lambda r: r["policy"] == "ll_error", "#8c564b", "x"),
]
LEVELS = [("Random", "random", "#7f7f7f", (0, (1, 2))),
          ("Round-robin", "round_robin", "#000000", (0, (4, 2)))]


def load(*folders):
    rows = []
    for folder in folders:
        path = FULL / folder / "summary.csv"
        if path.exists(): rows += list(csv.DictReader(path.open()))
    return rows


def draw(rows, rules, title, path, plt):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    for name, policy, color, style in LEVELS:
        level = [r for r in rows if r["policy"] == policy]
        for ax, metric in zip(axes, ("mean", "p99")):
            if level and level[0]["queue_growth_flag"] == "0":
                ax.axhline(float(level[0][metric]), color=color, linestyle=style,
                           linewidth=.9, label=f"{name} (0 msgs)")
    for name, keep, color, marker in rules:
        series = sorted((r for r in rows if keep(r) and float(r["messages_per_job"]) > 0
                         and r["queue_growth_flag"] == "0"),
                        key=lambda r: float(r["messages_per_job"]))
        if not series: continue
        for ax, metric in zip(axes, ("mean", "p99")):
            ax.errorbar([float(r["messages_per_job"]) for r in series],
                        [float(r[metric]) for r in series],
                        yerr=[T95 * float(r[metric + "_se"]) for r in series],
                        color=color, marker=marker, markersize=4, linewidth=1.1,
                        capsize=2, label=name)
    for ax, metric in zip(axes, ("Mean", "p99")):
        ax.set(xscale="log", yscale="log", xlabel="Measured messages per job",
               ylabel=f"{metric} response time")
        ax.grid(alpha=.25, which="both")
    axes[1].legend(fontsize=7, bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output", type=Path, default=ROOT / "docs/figures")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(a.output / ".mplconfig"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    exp = load("exponential_all", "sparse_all", "variants")
    for n, lam in (("100", "0.9"), ("32", "0.95")):
        rows = [r for r in exp if r["n"] == n and r["lambda"] == lam and r["dist"] == "exp"]
        draw(rows, EXPONENTIAL, f"Exponential sizes, N={n}, λ={lam}",
             a.output / f"exp_n{n}_l{lam}.pdf", plt)
    heavy = load("heavy_all", "heavy_sparse_all")
    for dist, scv in (("lognormal", "16.0"), ("bounded_pareto", "16.0")):
        for pred, words in (("alpha", "α=0.5 predictions"), ("exp", "exponential predictions")):
            rows = [r for r in heavy if r["dist"] == dist and r["scv"] == scv
                    and r["prediction"] == pred]
            name = "Lognormal" if dist == "lognormal" else "Bounded Pareto"
            draw(rows, HEAVY, f"{name}, C²={float(scv):g}, {words}, N=32, λ=0.9",
                 a.output / f"heavy_{dist}_scv{float(scv):g}_{pred}.pdf", plt)
    print(f"Saved report figures in {a.output}")


if __name__ == "__main__": main()
