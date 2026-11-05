#!/usr/bin/env python3
"""Run the extended, paired-seed CS2242 experiment manifest.

Modes define complete reproducible grids. Use --quick only for a smoke run;
the default uses ten seeds and the durations recorded in each mode.
"""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import math
import os
import statistics
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("policy dist prediction timing ties overtime n lambda horizon warm interval scv "
          "alpha sample_prob pull_rate error_threshold completions seed jobs messages "
          "messages_per_job mean p99 regret_all regret_examined tie_rate estimate_error "
          "early_queue late_queue sample_d probe_requests probe_replies status_messages "
          "service_mean service_max").split()
TEXT = {"policy", "dist", "prediction", "timing", "ties", "overtime", "duration_status"}
INTEGERS = {"n", "completions", "seed", "jobs", "messages", "sample_d", "probe_requests", "probe_replies", "status_messages"}
METRICS = ("messages_per_job", "mean", "p99", "regret_all", "regret_examined",
           "tie_rate", "estimate_error", "early_queue", "late_queue", "service_mean", "service_max")


def policy_spec(policy, **opts):
    return {"policy": policy, **opts}


def manifest(mode, full_grid=False):
    """Return setting and policy dictionaries; all report costs are measured."""
    cases = []
    if mode in ("fig4", "all"):
        ps = [policy_spec("random"), policy_spec("round_robin")]
        for t in (.25, 1, 2, 5, 10, 15, 20, 25):
            for p in ("stale2", "record_insert", "time_based"):
                ps.append(policy_spec(p, interval=t))
        cases.append(("fig4", dict(n=100, lam=.9, dist="exp", prediction="exact",
                                   horizon=50000, warm=5000), ps))
    if mode in ("exponential", "all"):
        for n in (32, 100):
            for lam in (.7, .9, .95):
                ps = [policy_spec(p) for p in ("random", "round_robin", "fresh2",
                                                    "fresh2_left", "jiq", "ll_none", "ll_updated")]
                ps += [policy_spec("pull", pull_rate=r) for r in (.1, .5, 2)]
                ps += [policy_spec("count_report", completions=k) for k in (2, 3, 5, 9, 18)]
                ps += [policy_spec("ll_error", error_threshold=e) for e in (1, 2, 4)]
                for t in (2, 5, 10, 20):
                    for p in ("stale2", "record_insert", "ri2", "time_based",
                              "jiq_ri", "ll_total"):
                        ps.append(policy_spec(p, interval=t))
                    ps.append(policy_spec("lsq_sample", interval=t,
                                          sample_prob=min(1, 1 / (2 * lam * t))))
                ps += [policy_spec("lsq_sample_d", sample_d=d) for d in (1, 2)]
                cases.append(("exponential", dict(n=n, lam=lam, dist="exp", prediction="exact",
                                                  horizon=20000 if lam == .95 else 8000,
                                                  warm=4000 if lam == .95 else 800), ps))
    if mode in ("heavy", "all"):
        configurations = [(32, .9)] if not full_grid else [
            (n, lam) for n in (32, 100) for lam in (.7, .9, .95)]
        for n, lam in configurations:
            for dist in ("lognormal", "bounded_pareto"):
                for scv in (1, 4, 16, 64):
                    for prediction in ("exact", "alpha", "exp"):
                        ps = [policy_spec(p) for p in ("random", "round_robin", "fresh2",
                                                            "fresh2_left", "jiq", "ll_none",
                                                            "ll_updated")]
                        ps += [policy_spec("pull", pull_rate=r) for r in (.1, .5, 2)]
                        ps += [policy_spec("count_report", completions=k)
                               for k in (2, 3, 5, 9, 18)]
                        for t in (2, 5, 10):
                            for p in ("stale2", "record_insert", "ri2", "time_based",
                                      "ll_total", "jiq_ri"):
                                ps.append(policy_spec(p, interval=t))
                            ps.append(policy_spec("lsq_sample", interval=t,
                                                  sample_prob=min(1, 1 / (2 * lam * t))))
                        ps += [policy_spec("ll_error", error_threshold=e) for e in (1, 2, 4)]
                        ps += [policy_spec("lsq_sample_d", sample_d=d) for d in (1, 2)]
                        cases.append(("heavy", dict(n=n, lam=lam, dist=dist, scv=scv,
                                                     prediction=prediction, horizon=10000,
                                                     warm=2000), ps))
    if mode in ("heavy_sparse", "all"):
        # Published sparse-feedback triggers on the heavy grid's settings and seeds.
        for dist in ("lognormal", "bounded_pareto"):
            for scv in (1, 4, 16, 64):
                for prediction in ("exact", "alpha", "exp"):
                    ps = [policy_spec(p, completions=k) for p in ("msr_dt", "msr_et")
                          for k in (2, 3, 5, 9, 18)]
                    cases.append(("heavy_sparse", dict(n=32, lam=.9, dist=dist, scv=scv,
                                                        prediction=prediction, horizon=10000,
                                                        warm=2000), ps))
    if mode in ("sparse", "all"):
        for n in (32, 100):
            for lam in (.7, .9, .95):
                ps = [policy_spec(p, completions=k)
                      for p in ("count_report", "msr_dt", "msr_et")
                      for k in (2, 3, 5, 9, 18)]
                ps += [policy_spec("record_insert", interval=t, timing=timing)
                       for t in (2, 5, 10, 20)
                       for timing in ("sync", "staggered", "sync_exp", "async_exp")]
                cases.append(("sparse", dict(n=n, lam=lam, dist="exp", prediction="exact",
                                             horizon=8000, warm=800), ps))
    if mode in ("variants", "all"):
        base = dict(n=100, lam=.9, dist="exp", prediction="exact", horizon=8000, warm=800)
        ps = [policy_spec("record_insert", interval=10, timing=timing,
                          ties=ties, age_correct=age)
              for timing in ("sync", "staggered") for ties in ("random", "fixed")
              for age in (False, True)]
        ps += [policy_spec("stale2", interval=10, timing=timing)
               for timing in ("sync", "staggered")]
        ps += [policy_spec("ri2", interval=10), policy_spec("fresh2_left")]
        cases.append(("variants", base, ps))
        # LSQ-Sample refreshes one worker at a time, like staggered reports.
        ps = [policy_spec("lsq_sample", interval=t, sample_prob=1 / (2 * .9 * t),
                          age_correct=age)
              for t in (2, 5, 10, 20) for age in (False, True)]
        cases.append(("lsq_age", base, ps))
        for overtime in ("floor", "mean1"):
            ps = [policy_spec("ll_total", interval=t, overtime=overtime)
                  for t in (2, 5, 10)]
            cases.append(("overtime", dict(n=32, lam=.9, dist="lognormal", scv=16,
                                            prediction="exp", horizon=20000, warm=4000), ps))
        ps = [policy_spec("ll_total", interval=2, timing=timing)
              for timing in ("sync", "staggered", "sync_exp", "async_exp")]
        ps += [policy_spec("ll_updated"), policy_spec("ll_none")]
        cases.append(("ll_timing", dict(n=32, lam=.9, dist="lognormal", scv=16,
                                        prediction="exp", horizon=10000, warm=2000), ps))
    if mode in ("lsq", "all"):
        for n in (32, 100):
            for lam in (.7, .9, .95):
                ps = [policy_spec("lsq_sample_d", sample_d=d) for d in (1, 2, 4)]
                ps += [policy_spec("lsq_sample", sample_prob=1)]
                ps += [policy_spec("lsq_sample", interval=t, sample_prob=1 / (2 * lam * t))
                       for t in (2, 5, 10, 20)]
                ps += [policy_spec("record_insert", interval=1 / (2 * d * lam))
                       for d in (1, 2, 4)]
                ps += [policy_spec("fresh2")]
                cases.append(("lsq", dict(n=n, lam=lam, dist="exp", prediction="exact",
                                          horizon=20000 if lam == .95 else 8000,
                                          warm=4000 if lam == .95 else 800), ps))
    if mode in ("pull", "all"):
        for n in (32, 100):
            for lam in (.7, .9, .95):
                ps = [policy_spec(p, pull_rate=r) for p in ("pull_rcpb", "pull_rcpb_c1")
                      for r in (.1, .5, 2, 10, 20)]
                cases.append(("pull", dict(n=n, lam=lam, dist="exp", prediction="exact",
                    horizon=20000 if lam == .95 else 8000, warm=4000 if lam == .95 else 800), ps))
                for dist in ("lognormal", "bounded_pareto"):
                    for scv in (1, 4, 16, 64):
                        ps = [policy_spec(p, pull_rate=r) for p in ("pull_rcpb", "pull_rcpb_c1")
                              for r in (.1, .5, 2)]
                        cases.append(("pull", dict(n=n, lam=lam, dist=dist, scv=scv,
                            prediction="exact", horizon=10000, warm=2000), ps))
    if mode in ("ties", "all"):
        for n in (32, 100):
            for lam in (.7, .9, .95):
                ps = [policy_spec("record_insert", interval=t, ties=ties)
                      for t in (10, 20, 50, 100, 200, 500, 1000)
                      for ties in ("random", "fixed")]
                ps += [policy_spec("round_robin")]
                cases.append(("ties", dict(n=n, lam=lam, dist="exp", prediction="exact",
                                           horizon=50000, warm=10000), ps))
    return cases


def option_args(base, policy, seed):
    merged = {**base, **policy, "seed": seed}
    return [piece for key, value in merged.items()
            for piece in ("--" + ("lambda" if key == "lam" else key.replace("_", "-")),
                          str(int(value)) if isinstance(value, bool) else str(value))]


def run_case(binary, base, policy, seed):
    result = subprocess.check_output([str(binary), *option_args(base, policy, seed)], text=True)
    values = next(csv.reader([result.strip()]))
    if len(values) != len(FIELDS):
        raise ValueError(f"Expected {len(FIELDS)} fields, got {len(values)}")
    row = dict(zip(FIELDS, values))
    for key, value in row.items():
        if key in INTEGERS: row[key] = int(value)
        elif key not in TEXT: row[key] = float(value)
    row["age_correct"] = int(policy.get("age_correct", False))
    row["suite"] = base["suite"] if "suite" in base else ""
    return row


def summarize(rows):
    labels = ("suite", "policy", "dist", "prediction", "timing", "ties", "overtime",
              "age_correct", "n", "lambda", "horizon", "warm", "interval", "scv",
              "alpha", "sample_prob", "pull_rate", "error_threshold", "completions", "sample_d")
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in labels)].append(row)
    output = []
    for key, group in groups.items():
        item = dict(zip(labels, key))
        item["seeds"] = len(group)
        for metric in METRICS:
            # Historical CSVs predate service-size diagnostics; do not invent them.
            if any(metric not in r for r in group): continue
            vals = [r[metric] for r in group]
            item[metric] = statistics.mean(vals)
            item[metric + "_se"] = (statistics.stdev(vals) / math.sqrt(len(vals))
                                    if len(vals) > 1 else 0)
        item["growth_seed_count"] = sum(r["late_queue"] > 1.2 * r["early_queue"] + .2 for r in group)
        item["queue_growth_flag"] = int(item["late_queue"] > 1.2 * item["early_queue"] + .2)
        output.append(item)
    return sorted(output, key=lambda r: (r["suite"], r["dist"], r["scv"], r["prediction"],
                                          r["n"], r["lambda"], r["policy"], r["interval"]))


def render(summary, out):
    os.environ.setdefault("MPLCONFIGDIR", str(out / ".mplconfig"))
    os.environ.setdefault("XDG_CACHE_HOME", str(out / ".cache"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    def margin(row, metric):
        critical = {5: 2.776, 10: 2.262}.get(row["seeds"], 1.96)
        return critical * row[metric + "_se"]
    groups = defaultdict(list)
    for row in summary:
        if row["suite"] in ("fig4", "exponential", "heavy", "heavy_sparse", "sparse", "lsq", "ties", "pull"):
            key = tuple(row[k] for k in ("suite", "n", "lambda", "dist", "scv", "prediction"))
            groups[key].append(row)
    plotdir = out / "plots"; plotdir.mkdir(exist_ok=True)
    figure_rows = [r for r in summary if r["suite"] == "fig4"]
    if figure_rows:
        fig, ax = plt.subplots(figsize=(7.5, 4.7))
        for policy, label in (("stale2", "Two stale choices"),
                              ("time_based", "Time based"),
                              ("record_insert", "Record insert")):
            series = sorted((r for r in figure_rows if r["policy"] == policy),
                            key=lambda r: r["interval"])
            ax.errorbar([r["interval"] for r in series], [r["mean"] for r in series],
                        yerr=[margin(r, "mean") for r in series],
                        marker="o", capsize=2, label=label)
        random_row = next(r for r in figure_rows if r["policy"] == "random")
        ax.axhline(random_row["mean"], linestyle="--", color="gray", label="One choice")
        rr_row = next(r for r in figure_rows if r["policy"] == "round_robin")
        ax.axhline(rr_row["mean"], linestyle=":", color="black", label="Round robin")
        ax.set(xlabel="Synchronous update interval T", ylabel="Mean response time",
               title="Mitzenmacher Figure 4 policies · N=100, λ=0.9")
        ax.legend(); ax.grid(alpha=.2); fig.tight_layout()
        fig.savefig(plotdir / "figure4_full.png", dpi=170)
        plt.close(fig)
    def series_label(r):
        label = {"lsq_sample": "lsq_prob_one", "pull": "pull_suppressed"}.get(r["policy"], r["policy"])
        if r["policy"] == "lsq_sample_d": label += f" d={r['sample_d']}"
        if r["timing"] != "sync": label += f" {r['timing']}"
        if r["age_correct"]: label += " age"
        return label
    # Dark tab20 shades first, so small plots rarely need the pale ones.
    colors = plt.get_cmap("tab20").colors[0::2] + plt.get_cmap("tab20").colors[1::2]
    markers = "os^vD<>pPX*h"
    for (suite, n, lam, dist, scv, pred), group in groups.items():
        fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5))
        flagged = sum(r["queue_growth_flag"] or r.get("duration_status", "duration_check_pass") != "duration_check_pass" for r in group)
        group = [r for r in group if not r["queue_growth_flag"] and r.get("duration_status", "duration_check_pass") == "duration_check_pass"]
        labels = sorted({series_label(r) for r in group})
        for i, label in enumerate(labels):
            series = sorted((r for r in group if series_label(r) == label),
                            key=lambda r: r["messages_per_job"])
            # Zero-message rules cannot sit on a log axis; draw them as levels.
            # Work-aware rules with exact sizes are oracles in this model.
            oracle = label.startswith("ll_") and pred == "exact"
            if all(r["messages_per_job"] == 0 for r in series):
                for ax, metric in zip(axes, ("mean", "p99")):
                    ax.axhline(series[0][metric], color=colors[i % 20], linewidth=.8,
                               linestyle=(0, (1, 2)),
                               label=f"{label} (0 msgs{', oracle' if oracle else ''})")
                continue
            series = [r for r in series if r["messages_per_job"] > 0]
            for ax, metric in zip(axes, ("mean", "p99")):
                ax.errorbar([r["messages_per_job"] for r in series],
                            [r[metric] for r in series],
                            yerr=[margin(r, metric) for r in series],
                            color=colors[i % 20], marker=markers[i % len(markers)],
                            markersize=3.5, linewidth=1, capsize=2,
                            linestyle="--" if oracle else "-",
                            label=label + (" (oracle)" if oracle else ""))
        for ax, metric in zip(axes, ("mean", "p99")):
            ax.set(xscale="log", yscale="log", xlabel="Measured messages per job",
                   ylabel=f"{metric} response time")
            ax.grid(alpha=.2, which="both")
        axes[1].legend(fontsize=6, bbox_to_anchor=(1.02, 1), loc="upper left")
        fig.suptitle(f"{suite}: N={n}, λ={lam}, {dist} SCV={scv}, {pred} predictions; {flagged} growth/unresolved cells omitted")
        fig.tight_layout()
        name = f"{suite}_n{n}_l{lam}_{dist}_scv{scv}_{pred}.png"
        fig.savefig(plotdir / name, dpi=170, bbox_inches="tight")
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("fig4", "exponential", "heavy", "heavy_sparse", "sparse",
                                 "variants", "lsq", "ties", "pull", "all"),
                        default="exponential")
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument("--resume", action="store_true", help="Resume matching checkpoint.csv")
    parser.add_argument("--no-plots", action="store_true", help="Save data without rendering figures")
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--full-grid", action="store_true")
    parser.add_argument("--case", type=int, help="Run only one 1-based setting from the mode")
    parser.add_argument("--horizon", type=float, help="Override the manifest run length")
    parser.add_argument("--warm", type=float, help="Override the manifest warm-up")
    parser.add_argument("--output", type=Path, default=ROOT / "results/full")
    parser.add_argument("--render-only", action="store_true",
                        help="Redraw plots from an existing summary.csv")
    args = parser.parse_args()
    if args.render_only:
        with (args.output / "summary.csv").open() as f:
            summary = list(csv.DictReader(f))
        for row in summary:
            for key, value in row.items():
                if key in INTEGERS or key in ("seeds", "age_correct", "queue_growth_flag", "growth_seed_count"):
                    row[key] = int(value)
                elif key not in TEXT and key != "suite": row[key] = float(value)
        render(summary, args.output)
        return
    if args.workers < 1: raise ValueError("workers must be positive")
    if args.seeds < 2: raise ValueError("At least two seeds are required for intervals")
    args.output.mkdir(parents=True, exist_ok=True)
    binary = args.output / "sim_full"
    subprocess.run(["c++", "-std=c++20", "-O3", "-Wall", "-Wextra", "-pedantic",
                    str(ROOT / "src/sim_full.cpp"), "-o", str(binary)], check=True)
    cases = manifest(args.mode, args.full_grid)
    if args.case is not None:
        if args.case < 1 or args.case > len(cases): raise ValueError("Invalid case index")
        cases = [cases[args.case - 1]]
    requests, tasks = [], {}
    for suite, setting, policies in cases:
        base = dict(setting)
        if args.horizon is not None: base["horizon"] = args.horizon
        if args.warm is not None: base["warm"] = args.warm
        if args.quick:
            base["horizon"] = 600 if suite != "fig4" else 2000
            base["warm"] = base["horizon"] / 10
            policies = policies[:min(8, len(policies))]
        for seed in range(1, args.seeds + 1):
            for policy in policies:
                canonical = dict(base)
                # Count-only routing never reads predictions. Reuse the EXACT
                # same deterministic simulation across prediction labels, never
                # across seeds. Preserve every requested per-seed row.
                if not policy["policy"].startswith("ll_"):
                    canonical["prediction"] = "exact"
                key = json.dumps([canonical, policy, seed], sort_keys=True)
                tasks[key] = (canonical, policy, seed)
                requests.append((key, suite, base["prediction"]))
    fingerprint = hashlib.sha256((
        (ROOT / "src/sim_full.cpp").read_text() + Path(__file__).read_text() +
        json.dumps(requests)).encode()).hexdigest()
    metadata = args.output / "manifest.json"
    checkpoint = args.output / "checkpoint.csv"
    completed = {}
    if args.resume:
        saved = json.loads(metadata.read_text())
        if saved["fingerprint"] != fingerprint:
            raise ValueError("Checkpoint code or manifest differs; use a new output folder")
        with checkpoint.open() as f:
            for record in csv.DictReader(f):
                key = record.pop("task_key")
                for k, v in record.items():
                    if k in INTEGERS or k == "age_correct": record[k] = int(v)
                    elif k not in TEXT and k != "suite": record[k] = float(v)
                completed[key] = record
    else:
        if checkpoint.exists():
            raise ValueError("Output already contains a checkpoint; use --resume or a new folder")
        metadata.write_text(json.dumps({"fingerprint": fingerprint,
            "command": __import__("sys").argv, "unique_runs": len(tasks),
            "per_seed_rows": len(requests), "count_only_prediction_reuse": True}, indent=2) + "\n")
    columns = ["suite", "age_correct", *FIELDS]
    with checkpoint.open("a" if args.resume else "w", newline="") as f:
        writer = csv.DictWriter(f, ["task_key", *columns])
        if not args.resume: writer.writeheader()
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            pending = {pool.submit(run_case, binary, *spec): key
                       for key, spec in tasks.items() if key not in completed}
            print(f"{len(requests)} per-seed rows; {len(tasks)} distinct runs; "
                  f"{len(completed)} resumed; {args.workers} workers", flush=True)
            for future in as_completed(pending):
                key = pending[future]
                row = future.result()
                completed[key] = row
                writer.writerow({"task_key": key, **row}); f.flush()
                if len(completed) % 100 == 0 or len(completed) == len(tasks):
                    print(f"Completed {len(completed)}/{len(tasks)} simulations", flush=True)
    rows = [{**completed[key], "suite": suite, "prediction": prediction}
            for key, suite, prediction in requests]
    with (args.output / "seed_results.csv").open("w", newline="") as f:
        columns = ["suite", "age_correct", *FIELDS]
        w = csv.DictWriter(f, columns); w.writeheader(); w.writerows(rows)
    summary = summarize(rows)
    with (args.output / "summary.csv").open("w", newline="") as f:
        columns = list(summary[0])
        w = csv.DictWriter(f, columns); w.writeheader(); w.writerows(summary)
    if not args.no_plots: render(summary, args.output)
    print(f"Saved {len(rows)} paired runs in {args.output}")


if __name__ == "__main__": main()
