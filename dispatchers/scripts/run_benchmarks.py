#!/usr/bin/env python3
"""Thorough multi-core hardware benchmark runner and figure generator for the
microsecond RPC dispatcher (Worktree: dispatchers).

Runs ~1-second paired-seed open-loop experiments on pinned physical CPU cores,
including unconfounded mid-RPC overrun ablations (work_completion_ack vs.
work_error_completion vs. work_overrun), and reports BOTH mean ± 95% Student-t
intervals AND median [min, max], drain-inclusive completed throughput, logical
protocol messages/RPC, involuntary context switches, and latency growth ratios.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import random
import subprocess
import time
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def run_one(binary: Path, args_list: list[str]) -> dict[str, str]:
    cmd = [str(binary), *args_list]
    out = subprocess.check_output(cmd, text=True)
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Unexpected output from {' '.join(cmd)}:\n{out}")
    header = lines[0].split(",")
    vals = lines[1].split(",")
    return dict(zip(header, vals))


def t_mult(n: int) -> float:
    table = {2: 12.706, 3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571, 7: 2.447,
             8: 2.365, 9: 2.306, 10: 2.262}
    return table.get(n, 1.96)


def summarize(rows: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str, str], list[dict[str, str]]] = defaultdict(list)
    order: list[tuple[str, str, str]] = []
    for r in rows:
        key = (r["experiment"], r["label"], r["policy"])
        if key not in grouped:
            order.append(key)
        grouped[key].append(r)

    summary = []
    for key in order:
        exp, label, policy = key
        grp = grouped[key]
        n = len(grp)
        mult = t_mult(n)

        def stats(col: str) -> tuple[float, float, float, float, float]:
            arr = np.array([float(x[col]) for x in grp], dtype=float)
            mean = float(np.mean(arr))
            med = float(np.median(arr))
            se = float(np.std(arr, ddof=1) / math.sqrt(n)) if n > 1 else 0.0
            return mean, med, mult * se, float(np.min(arr)), float(np.max(arr))

        msg_m, msg_med, msg_ci, _, _ = stats("protocol_msgs_per_rpc")
        mean_m, mean_med, mean_ci, mean_min, mean_max = stats("mean_us")
        p99_m, p99_med, p99_ci, p99_min, p99_max = stats("p99_us")
        p999_m, p999_med, p999_ci, _, _ = stats("p999_us")
        disp_m, _, disp_ci, _, _ = stats("dispatch_path_ns_per_rpc")
        cpu_m, _, cpu_ci, _, _ = stats("dispatcher_thread_cpu_ns_per_rpc")
        drate_m, _, _, _, _ = stats("dispatch_rate_krps")
        crate_m, _, _, _, _ = stats("completed_krps")
        dsec_m, _, _, _, _ = stats("drain_elapsed_sec")
        ov_m, _, _, _, _ = stats("overrun_alerts")
        ctx_m, ctx_med, _, _, ctx_max = stats("involuntary_ctx_switches")
        gr_m, _, _, _, gr_max = stats("latency_growth_ratio")
        awf_m, _, _, _, _ = stats("adaptive_work_frac")
        aew_m, _, _, _, _ = stats("adaptive_ewma")

        summary.append({
            "experiment": exp,
            "label": label,
            "policy": policy,
            "seeds": n,
            "drain_elapsed_sec": dsec_m,
            "dispatch_rate_krps": drate_m,
            "completed_krps": crate_m,
            "protocol_msgs_per_rpc": msg_m,
            "protocol_msgs_per_rpc_ci": msg_ci,
            "mean_us": mean_m,
            "mean_us_ci": mean_ci,
            "mean_us_med": mean_med,
            "mean_us_min": mean_min,
            "mean_us_max": mean_max,
            "p99_us": p99_m,
            "p99_us_ci": p99_ci,
            "p99_us_med": p99_med,
            "p99_us_min": p99_min,
            "p99_us_max": p99_max,
            "p999_us": p999_m,
            "p999_us_ci": p999_ci,
            "p999_us_med": p999_med,
            "dispatch_path_ns_per_rpc": disp_m,
            "dispatch_path_ns_ci": disp_ci,
            "dispatcher_thread_cpu_ns_per_rpc": cpu_m,
            "dispatcher_thread_cpu_ns_ci": cpu_ci,
            "overrun_alerts": ov_m,
            "involuntary_ctx_mean": ctx_m,
            "involuntary_ctx_med": ctx_med,
            "involuntary_ctx_max": ctx_max,
            "latency_growth_mean": gr_m,
            "latency_growth_max": gr_max,
            "adaptive_work_frac": awf_m,
            "adaptive_ewma": aew_m,
        })
    return summary


def make_plots(summary: list[dict[str, object]], out_dir: Path) -> None:
    plt.rcParams.update({
        "font.size": 10,
        "axes.grid": True,
        "grid.alpha": 0.3,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    # --- Figure 1: Exponential Frontier (mean ± 95% CI vs protocol msgs/RPC) ---
    exp_rows = [r for r in summary if r["experiment"] == "exp_frontier"]
    if exp_rows:
        fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.4))
        by_label = {r["label"]: r for r in exp_rows}

        for ax, metric, ci_col, title in [
            (axes[0], "mean_us", "mean_us_ci", "Mean RPC Latency (µs, mean ± 95% CI)"),
            (axes[1], "p99_us", "p99_us_ci", "p99 RPC Latency (µs, mean ± 95% CI)"),
        ]:
            for lbl, ls, col in [
                ("random", ":", "#555555"),
                ("round_robin", "-.", "#777777"),
            ]:
                if lbl in by_label:
                    ax.axhline(float(by_label[lbl][metric]), linestyle=ls,
                               color=col, linewidth=1.3,
                               label=f"{lbl.replace('_', ' ').title()} (0 msgs)")

            for prefix, name, marker, col in [
                ("msr_et_K", "MSR-ET (mirrored)", "^", "#2ca02c"),
                ("periodic_sync_T", "Periodic sync", "o", "#1f77b4"),
                ("work_overrun_th", "Work-overrun (α=0.5)", "s", "#d62728"),
            ]:
                pts = sorted(
                    [r for r in exp_rows if str(r["label"]).startswith(prefix)],
                    key=lambda x: float(x["protocol_msgs_per_rpc"]),
                )
                if pts:
                    xs = [float(p["protocol_msgs_per_rpc"]) for p in pts]
                    ys = [float(p[metric]) for p in pts]
                    es = [float(p[ci_col]) for p in pts]
                    ax.errorbar(xs, ys, yerr=es, marker=marker, color=col,
                                linewidth=1.8, markersize=6, capsize=3, label=name)

            for lbl, name, marker, col in [
                ("periodic_async_T10", "Periodic async (T=10)", "X", "#e377c2"),
                ("periodic_age_T10", "Periodic async + age (T=10)", "P", "#17becf"),
                ("jiq", "JIQ", "D", "#ff7f0e"),
                ("completion_ack", "Completion ack", "v", "#8c564b"),
                ("fresh2", "Fresh 2-choice", "*", "#9467bd"),
            ]:
                if lbl in by_label:
                    r = by_label[lbl]
                    ax.errorbar([float(r["protocol_msgs_per_rpc"])], [float(r[metric])],
                                yerr=[float(r[ci_col])], marker=marker, markersize=8,
                                color=col, capsize=3, linestyle="none", zorder=5, label=name)

            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel("Protocol status messages per RPC")
            ax.set_ylabel("Latency (µs)")
            ax.set_title(title)

        handles, labels = axes[0].get_legend_handles_labels()
        fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 1.06),
                   ncol=4, fontsize=8.5, frameon=False)
        fig.tight_layout(rect=[0, 0, 1, 0.88])
        fig.savefig(out_dir / "fig_exp_frontier.pdf", bbox_inches="tight")
        fig.savefig(out_dir / "fig_exp_frontier.png", dpi=180, bbox_inches="tight")
        plt.close(fig)

    # --- Figure 2: Async Heartbeat Herding (mean ± 95% CI + median diamonds) ---
    herding_labels = [
        ("random", "Random\n(0 msgs)"),
        ("periodic_async_T10", "Async Periodic\n(0.11 msgs)"),
        ("periodic_age_T10", "Async + Age\n(0.11 msgs)"),
        ("periodic_sync_T10", "Sync Periodic\n(0.12 msgs)"),
        ("msr_et_K3", "MSR-ET K=3\n(~0.09 msgs)"),
        ("fresh2", "Fresh-2\n(4.0 msgs)"),
    ]
    if exp_rows:
        by_label = {r["label"]: r for r in exp_rows}
        present = [(k, lbl) for k, lbl in herding_labels if k in by_label]
        if present:
            fig, ax = plt.subplots(figsize=(8.8, 4.2))
            x = np.arange(len(present))
            w = 0.36
            means = [float(by_label[k]["mean_us"]) for k, _ in present]
            means_ci = [float(by_label[k]["mean_us_ci"]) for k, _ in present]
            means_med = [float(by_label[k]["mean_us_med"]) for k, _ in present]
            p99s = [float(by_label[k]["p99_us"]) for k, _ in present]
            p99s_ci = [float(by_label[k]["p99_us_ci"]) for k, _ in present]
            p99s_med = [float(by_label[k]["p99_us_med"]) for k, _ in present]
            ax.bar(x - w / 2, means, w, yerr=means_ci, capsize=3,
                   label="Mean latency (mean ± 95% CI)", color="#1f77b4", alpha=0.88)
            ax.bar(x + w / 2, p99s, w, yerr=p99s_ci, capsize=3,
                   label="p99 latency (mean ± 95% CI)", color="#ff7f0e", alpha=0.88)
            ax.scatter(x - w / 2, means_med, marker="D", color="black", s=24,
                       zorder=5, label="Median across seeds")
            ax.scatter(x + w / 2, p99s_med, marker="D", color="black", s=24, zorder=5)
            ax.set_xticks(x)
            ax.set_xticklabels([lbl for _, lbl in present], fontsize=9)
            ax.set_ylabel("Latency (µs)")
            ax.set_title("Multi-Core Herding from Asynchronous Heartbeats (N=6, λ=0.85, ~1 s/run)")
            ax.legend(fontsize=8.5)
            fig.tight_layout()
            fig.savefig(out_dir / "fig_async_herding.pdf", bbox_inches="tight")
            fig.savefig(out_dir / "fig_async_herding.png", dpi=180, bbox_inches="tight")
            plt.close(fig)

    # --- Figure 3: Unconfounded Mid-RPC Overrun Ablation (Mean ± 95% CI + Median) ---
    panels = [
        ("heavy_alpha", "Lognormal SCV=16\nBounded ±50% Preds"),
        ("heavy_exp", "Lognormal SCV=16\nExponential Noise Preds"),
        ("bimodal_darc", "Persephone Bimodal (95/5)\nClass-Noisy Preds"),
    ]
    ablation_order = [
        ("work_completion_ack", "Work\nCompAck", "#8c564b"),
        ("work_error_completion", "WorkErr\nCompOnly", "#e377c2"),
        ("work_periodic", "Work\nPeriodic", "#1f77b4"),
        ("work_overrun", "Work\nOverrun", "#d62728"),
        ("adaptive_darc", "Adaptive\nDARC", "#17becf"),
        ("msr_et", "MSR-ET\n(Count)", "#2ca02c"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.6))
    plotted = False
    for ax, (exp_key, title) in zip(axes, panels):
        rows = {r["label"]: r for r in summary if r["experiment"] == exp_key}
        items = [(k, lbl, col) for k, lbl, col in ablation_order if k in rows]
        if not items:
            continue
        plotted = True
        xs = np.arange(len(items))
        means = [float(rows[k]["p99_us"]) for k, _, _ in items]
        cis = [float(rows[k]["p99_us_ci"]) for k, _, _ in items]
        meds = [float(rows[k]["p99_us_med"]) for k, _, _ in items]
        msgs = [float(rows[k]["protocol_msgs_per_rpc"]) for k, _, _ in items]
        cols = [col for _, _, col in items]
        bars = ax.bar(xs, means, yerr=cis, capsize=3, color=cols, alpha=0.88)
        ax.scatter(xs, meds, marker="D", color="black", s=28, zorder=5,
                   label="Seed median" if ax is axes[0] else None)
        top = max(m + c for m, c in zip(means, cis))
        for bar, mval, hi in zip(bars, msgs, [m + c for m, c in zip(means, cis)]):
            ax.text(bar.get_x() + bar.get_width() / 2, hi + top * 0.03,
                    f"{mval:.2f}m", ha="center", va="bottom", fontsize=8)
        ax.set_xticks(xs)
        ax.set_xticklabels([lbl for _, lbl, _ in items], fontsize=8)
        ax.set_ylabel("p99 Latency (µs)")
        ax.set_title(title)
        ax.set_ylim(0, top * 1.22)

    if plotted:
        axes[0].legend(loc="upper right", fontsize=8.5)
        fig.suptitle(
            "Direct Mid-RPC Overrun Ablation: Bars = Mean ± 95% CI, Diamonds = Median, Labels = Protocol Msgs/RPC",
            fontsize=10.5, y=1.02,
        )
        fig.tight_layout()
        fig.savefig(out_dir / "fig_overrun_ablation.pdf", bbox_inches="tight")
        fig.savefig(out_dir / "fig_overrun_ablation.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, default=Path("build/rpc_dispatch_bench"))
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seeds", type=int, default=7)
    parser.add_argument("--rpcs", type=int, default=200000)
    parser.add_argument("--warmup", type=int, default=20000)
    parser.add_argument("--high-rate-rpcs", type=int, default=300000)
    parser.add_argument("--high-rate-warmup", type=int, default=30000)
    parser.add_argument("--replot", action="store_true",
                        help="Regenerate figures from existing results/summary.csv")
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    if args.replot:
        with (args.out / "summary.csv").open() as f:
            summary = list(csv.DictReader(f))
        make_plots(summary, args.out)
        print("Replotted figures from", args.out / "summary.csv")
        return

    seeds = list(range(1, args.seeds + 1))
    jobs: list[tuple[str, str, list[str]]] = []

    # 1. Exponential frontier & async herding (~1.0 s/run, N=6, lambda=0.85, 25us)
    base_exp = ["--workers", str(args.workers), "--dist", "exp", "--prediction", "alpha",
                "--lambda", "0.85", "--mean-us", "25",
                "--warmup", str(args.warmup), "--rpcs", str(args.rpcs)]
    exp_configs = [
        ("random", ["--policy", "random"]),
        ("round_robin", ["--policy", "round_robin"]),
        ("fresh2", ["--policy", "fresh2"]),
        ("jiq", ["--policy", "jiq"]),
        ("completion_ack", ["--policy", "completion_ack"]),
        ("periodic_async_T10", ["--policy", "periodic_async", "--interval-mult", "10"]),
        ("periodic_age_T10", ["--policy", "periodic_age", "--interval-mult", "10"]),
        ("periodic_sync_T2", ["--policy", "periodic_sync", "--interval-mult", "2"]),
        ("periodic_sync_T5", ["--policy", "periodic_sync", "--interval-mult", "5"]),
        ("periodic_sync_T10", ["--policy", "periodic_sync", "--interval-mult", "10"]),
        ("msr_et_K2", ["--policy", "msr_et", "--msr-k", "2"]),
        ("msr_et_K3", ["--policy", "msr_et", "--msr-k", "3"]),
        ("msr_et_K5", ["--policy", "msr_et", "--msr-k", "5"]),
        ("work_error_comp_th1.5", ["--policy", "work_error_completion", "--work-thresh", "1.5"]),
        ("work_overrun_th0.75", ["--policy", "work_overrun", "--work-thresh", "0.75"]),
        ("work_overrun_th1.5", ["--policy", "work_overrun", "--work-thresh", "1.5"]),
    ]
    for lbl, extra in exp_configs:
        jobs.append(("exp_frontier", lbl, base_exp + extra))

    # 2. Heavy-tailed Lognormal SCV=16 (bounded alpha=0.5 vs exponential noise)
    #    Includes direct 3-way work ablation: work_completion_ack vs work_error_completion vs work_overrun
    for exp_key, pred in [("heavy_alpha", "alpha"), ("heavy_exp", "exp")]:
        base_h = ["--workers", str(args.workers), "--dist", "lognormal", "--scv", "16",
                  "--prediction", pred, "--alpha", "0.5",
                  "--lambda", "0.85", "--mean-us", "25",
                  "--warmup", str(args.warmup), "--rpcs", str(args.rpcs)]
        for lbl, extra in [
            ("jiq", ["--policy", "jiq"]),
            ("completion_ack", ["--policy", "completion_ack"]),
            ("msr_et", ["--policy", "msr_et", "--msr-k", "3"]),
            ("work_completion_ack", ["--policy", "work_completion_ack"]),
            ("work_error_completion", ["--policy", "work_error_completion", "--work-thresh", "1.0"]),
            ("work_periodic", ["--policy", "work_periodic", "--interval-mult", "2"]),
            ("work_overrun", ["--policy", "work_overrun", "--work-thresh", "1.0", "--overrun-cd", "1.5"]),
            ("adaptive_darc", ["--policy", "adaptive_darc", "--msr-k", "3", "--work-thresh", "1.0", "--overrun-cd", "1.5"]),
        ]:
            jobs.append((exp_key, lbl, base_h + extra))

    # 3. Persephone Bimodal GET/SCAN mix (95% short, 5% 20x long, class_noisy preds)
    base_bi = ["--workers", str(args.workers), "--dist", "bimodal",
               "--prediction", "class_noisy", "--alpha", "0.35",
               "--lambda", "0.85", "--mean-us", "25",
               "--warmup", str(args.warmup), "--rpcs", str(args.rpcs)]
    for lbl, extra in [
        ("jiq", ["--policy", "jiq"]),
        ("completion_ack", ["--policy", "completion_ack"]),
        ("msr_et", ["--policy", "msr_et", "--msr-k", "3"]),
        ("work_completion_ack", ["--policy", "work_completion_ack"]),
        ("work_error_completion", ["--policy", "work_error_completion", "--work-thresh", "1.0"]),
        ("work_periodic", ["--policy", "work_periodic", "--interval-mult", "2"]),
        ("work_overrun", ["--policy", "work_overrun", "--work-thresh", "1.0", "--overrun-cd", "1.5"]),
        ("adaptive_darc", ["--policy", "adaptive_darc", "--msr-k", "3", "--work-thresh", "1.0", "--overrun-cd", "1.5"]),
    ]:
        jobs.append(("bimodal_darc", lbl, base_bi + extra))

    # 4. High-rate stress (~510 kRPS, mean=10us, 300k measured RPCs -> ~0.6s/run)
    base_hi = ["--workers", str(args.workers), "--dist", "exp", "--prediction", "alpha",
               "--lambda", "0.85", "--mean-us", "10",
               "--warmup", str(args.high_rate_warmup), "--rpcs", str(args.high_rate_rpcs)]
    for lbl, extra in [
        ("fresh2", ["--policy", "fresh2"]),
        ("completion_ack", ["--policy", "completion_ack"]),
        ("periodic_async_T10", ["--policy", "periodic_async", "--interval-mult", "10"]),
        ("periodic_age_T10", ["--policy", "periodic_age", "--interval-mult", "10"]),
        ("msr_et_K3", ["--policy", "msr_et", "--msr-k", "3"]),
        ("work_error_completion", ["--policy", "work_error_completion", "--work-thresh", "1.0"]),
        ("work_overrun", ["--policy", "work_overrun", "--work-thresh", "1.0"]),
    ]:
        jobs.append(("high_rate_500krps", lbl, base_hi + extra))

    if (args.out / "raw_runs.csv").exists():
        raise SystemExit("Archive previous results or use a new --out directory.")
    tasks = [(exp, label, base, seed) for exp, label, base in jobs for seed in seeds]
    random.Random(20261210).shuffle(tasks)
    total_runs = len(tasks)
    root = Path(__file__).resolve().parents[1]
    sources = [*root.glob("include/*.hpp"), *root.glob("src/*.cpp"),
               Path(__file__).resolve(), root / "Makefile"]
    manifest = dict(started=time.time(), arguments={k:str(v) if isinstance(v,Path) else v
                    for k,v in vars(args).items()}, python=platform.python_version(),
                    platform=platform.platform(), binary_sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(),
                    source_sha256={str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sources}, order_seed=20261210,
                    run_order=[dict(experiment=e,label=l,seed=s) for e,l,_,s in tasks])
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    all_rows: list[dict[str, str]] = []
    for done, (exp_key, lbl, base_args, seed) in enumerate(tasks,1):
        row = run_one(args.binary, base_args + ["--seed", str(seed)])
        row["experiment"] = exp_key
        row["label"] = lbl
        all_rows.append(row)
        if done % 21 == 0 or done == total_runs:
            print(f"[{done}/{total_runs}] completed ({exp_key} / {lbl})", flush=True)

    order = {(exp,label):i for i,(exp,label,_) in enumerate(jobs)}
    all_rows.sort(key=lambda r:(order[r['experiment'],r['label']],int(r['seed'])))

    raw_fields = ["experiment", "label"] + [k for k in all_rows[0].keys() if k not in ("experiment", "label")]
    with (args.out / "raw_runs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=raw_fields, lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)

    summary = summarize(all_rows)
    with (args.out / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(summary)

    make_plots(summary, args.out)
    manifest['finished'] = time.time()
    (args.out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")

    print("\n=== BENCHMARK SUMMARY (MEAN ± 95% CI  AND  MEDIAN ACROSS SEEDS) ===")
    cur_exp = None
    for r in summary:
        if r["experiment"] != cur_exp:
            cur_exp = r["experiment"]
            print(f"\n--- {cur_exp} (drain={r['drain_elapsed_sec']:.2f}s/run, {r['seeds']} seeds) ---")
            print(
                f"{'Label':<22} {'CompkRPS':>8} {'PMsg/RPC':>8} "
                f"{'Mean(us)±CI':>15} {'MedMean':>8} "
                f"{'p99(us)±CI':>17} {'Medp99':>8} {'PathNs':>7} {'CPU/RPC':>8} {'CtxMax':>6} {'WorkFr':>6}"
            )
        m_str = f"{r['mean_us']:.1f}±{r['mean_us_ci']:.1f}"
        p_str = f"{r['p99_us']:.1f}±{r['p99_us_ci']:.1f}"
        print(
            f"{str(r['label']):<22} {r['completed_krps']:8.1f} {r['protocol_msgs_per_rpc']:8.3f} "
            f"{m_str:>15} {r['mean_us_med']:8.1f} "
            f"{p_str:>17} {r['p99_us_med']:8.1f} "
            f"{r['dispatch_path_ns_per_rpc']:7.1f} {r['dispatcher_thread_cpu_ns_per_rpc']:8.1f} "
            f"{r['involuntary_ctx_max']:6.0f} {r['adaptive_work_frac']:6.2f}"
        )


if __name__ == "__main__":
    main()
