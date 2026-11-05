#!/usr/bin/env python3
"""Extend every flagged heavy-grid cell at 2x and 4x duration.

Preserve all ten seed observations. Count-only cells share simulations across
prediction labels, as in run_full.py. A duration comparison passes only if neither run grows and both latency
changes fit within the sums of their 95% half-widths. Passing is a finite
run-length diagnostic, not proof of stationarity.
"""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from run_full import FIELDS, INTEGERS, TEXT, run_case, summarize

KEY = ("policy", "dist", "prediction", "timing", "ties", "overtime", "age_correct",
       "n", "lambda", "interval", "scv", "alpha", "sample_prob", "pull_rate",
       "error_threshold", "completions", "sample_d")


def typed(row):
    return {k: int(v) if k in INTEGERS or k in ("age_correct", "seeds", "growth_seed_count", "queue_growth_flag")
            else v if k in TEXT or k == "suite" else float(v) for k, v in row.items()}


def key(row):
    return tuple(row[k] for k in KEY)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--resume", action="store_true")
    a = p.parse_args()
    original = [typed(r) for r in csv.DictReader((a.base / "summary.csv").open())]
    selected = [r for r in original if r["queue_growth_flag"]]
    a.output.mkdir(parents=True, exist_ok=True)
    checkpoint = a.output / "checkpoint.csv"
    tasks, requests = {}, []
    for r in selected:
        for multiplier in (2, 4):
            base = {k: r[k] for k in ("n", "dist", "scv", "prediction", "horizon", "warm", "alpha")}
            base["lam"] = r["lambda"]
            base["horizon"] *= multiplier
            base["warm"] *= multiplier
            if not r["policy"].startswith("ll_"): base["prediction"] = "exact"
            policy = {k: r[k] for k in ("policy", "timing", "ties", "overtime", "age_correct",
                                      "interval", "sample_prob", "pull_rate", "error_threshold",
                                      "completions", "sample_d")}
            for seed in range(1, 11):
                task_key = json.dumps([base, policy, seed], sort_keys=True)
                tasks[task_key] = (base, policy, seed)
                requests.append((task_key, r["prediction"]))
    done = {}
    if a.resume:
        for row in csv.DictReader(checkpoint.open()):
            task_key = row.pop("task_key")
            if task_key not in tasks: raise ValueError("Checkpoint differs from requested study")
            done[task_key] = typed(row)
    elif checkpoint.exists():
        raise ValueError("Checkpoint exists; use --resume")
    columns = ["suite", "age_correct", *FIELDS]
    with checkpoint.open("a" if a.resume else "w", newline="") as f:
        writer = csv.DictWriter(f, ["task_key", *columns])
        if not a.resume: writer.writeheader()
        with ThreadPoolExecutor(max_workers=a.workers) as pool:
            futures = {pool.submit(run_case, a.base.resolve() / "sim_full", *spec): k
                       for k, spec in tasks.items() if k not in done}
            print(f"Following {len(selected)} flagged cells; {len(tasks)} distinct extended runs", flush=True)
            for future in as_completed(futures):
                k = futures[future]
                row = future.result(); row["suite"] = "heavy"
                writer.writerow({"task_key": k, **row}); f.flush(); done[k] = row
                if len(done) % 100 == 0 or len(done) == len(tasks):
                    print(f"Completed {len(done)}/{len(tasks)}", flush=True)
    rows = [{**done[k], "prediction": prediction} for k, prediction in requests]
    with (a.output / "seed_results.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, columns); w.writeheader(); w.writerows(rows)
    extended = summarize(rows)
    with (a.output / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, extended[0]); w.writeheader(); w.writerows(extended)
    lookup = {(key(r), r["horizon"]): r for r in extended}
    comparisons = []
    for r in selected:
        previous = r
        for multiplier in (2, 4):
            current = lookup[key(r), multiplier * r["horizon"]]
            item = {k: r[k] for k in KEY}
            item.update(multiplier=multiplier, early_queue=current["early_queue"],
                        late_queue=current["late_queue"], growth_seed_count=current["growth_seed_count"],
                        queue_growth_flag=current["queue_growth_flag"],
                        service_mean=current["service_mean"], service_max=current["service_max"])
            interval_pass = True
            for metric in ("mean", "p99"):
                change = current[metric] - previous[metric]
                allowed = 2.262 * (current[metric + "_se"] + previous[metric + "_se"])
                interval_pass &= abs(change) <= allowed
                item.update({metric + "_diagnostic": current[metric], metric + "_change": change,
                             metric + "_allowed": allowed})
            passed = interval_pass and not previous["queue_growth_flag"] and not current["queue_growth_flag"]
            item.update(interval_overlap=int(interval_pass),
                        status="last_two_durations_pass" if passed else "growth_unresolved")
            comparisons.append(item); previous = current
    with (a.output / "comparisons.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, comparisons[0]); w.writeheader(); w.writerows(comparisons)
    print(f"Saved extended diagnostics for {len(selected)} flagged policy cells", flush=True)


if __name__ == "__main__": main()
