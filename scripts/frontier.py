#!/usr/bin/env python3
"""List the message-budget Pareto frontier for each setting of a summary.

A policy setting is on the frontier for a metric if no other setting has both
no more measured messages per job and a strictly lower metric. Settings with a
queue-growth flag are excluded. Work-aware policies given exact sizes are
oracles in this model, so they are excluded unless --include-oracle is passed.
Earlier protocol variants are excluded unless --include-legacy is passed.
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

SETTING = ("n", "lambda", "dist", "scv", "prediction")
WORK = {"ll_total", "ll_none", "ll_updated", "ll_error"}
# Retained in raw data and code, but excluded from current comparisons.
LEGACY_POLICIES = frozenset({"lsq_sample", "pull"})
PERIODIC = {"stale2", "record_insert", "ri2", "time_based", "jiq_ri", "ll_total",
            "lsq_sample"}


def label(row):
    p = {"lsq_sample": "lsq_prob_one", "pull": "pull_suppressed"}.get(row["policy"], row["policy"])
    if row["policy"] == "lsq_sample": p += f" p={float(row['sample_prob']):g}"
    if row["policy"] == "lsq_sample_d": p += f" d={row['sample_d']}"
    if row["policy"] in PERIODIC: p += f" T={float(row['interval']):g}"
    if row["policy"] in ("count_report", "msr_dt", "msr_et"): p += f" K={row['completions']}"
    if row["policy"] in ("pull", "pull_rcpb", "pull_rcpb_c1"): p += f" rate={float(row['pull_rate']):g}"
    if row["policy"] == "ll_error": p += f" e={float(row['error_threshold']):g}"
    if row["timing"] != "sync": p += f" {row['timing']}"
    if row["age_correct"] == "1": p += " age"
    if row.get("ties", "random") != "random": p += f" ties={row['ties']}"
    if row.get("overtime", "floor") != "floor": p += f" overtime={row['overtime']}"
    return p


def frontier(rows, metric):
    rows = sorted(rows, key=lambda r: (float(r["messages_per_job"]), float(r[metric])))
    best, kept = float("inf"), []
    for r in rows:
        if float(r[metric]) < best:
            best = float(r[metric]); kept.append(r)
    return kept


def main():
    p = argparse.ArgumentParser()
    p.add_argument("summaries", type=Path, nargs="+")
    p.add_argument("--include-oracle", action="store_true")
    p.add_argument("--include-legacy", action="store_true",
                   help="Include earlier protocol variants for historical analysis")
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    groups = defaultdict(list)
    for path in a.summaries:
        for r in csv.DictReader(path.open()):
            if not a.include_legacy and r["policy"] in LEGACY_POLICIES:
                continue
            if not a.include_oracle and r["policy"] in WORK and r["prediction"] == "exact":
                continue
            groups[tuple(r[k] for k in SETTING)].append(r)
    out = []
    for key, rows in sorted(groups.items()):
        # A rule run in two suites keeps its longest run.
        longest = {}
        for r in rows:
            if label(r) not in longest or float(r["horizon"]) > float(longest[label(r)]["horizon"]):
                longest[label(r)] = r
        rows = [r for r in longest.values() if r["queue_growth_flag"] != "1"
                and r.get("duration_status", "duration_check_pass") == "duration_check_pass"]
        for metric in ("mean", "p99"):
            for r in frontier(rows, metric):
                out.append({**dict(zip(SETTING, key)), "metric": metric, "rule": label(r),
                            "messages_per_job": r["messages_per_job"], "value": r[metric],
                            "se": r[metric + "_se"], "horizon": r["horizon"], "warm": r["warm"],
                            "duration_status": r.get("duration_status", "not_audited")})
    with a.output.open("w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys()); w.writeheader(); w.writerows(out)
    print(f"Saved {len(out)} frontier points for {len(groups)} settings in {a.output}")


if __name__ == "__main__": main()
