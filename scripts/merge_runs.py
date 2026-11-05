#!/usr/bin/env python3
"""Combine independently run manifest cases and regenerate summary figures."""
import argparse
import csv
from pathlib import Path

from run_full import FIELDS, INTEGERS, TEXT, render, summarize


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    rows = []
    for folder in a.folders:
        with (folder / "seed_results.csv").open() as f:
            for row in csv.DictReader(f):
                row = {k: v for k, v in row.items() if v != ""}
                row.setdefault("sample_d", "2") # irrelevant default for historical policies
                if "probe_requests" not in row:
                    probes = int(row["messages"]) // 2 if row["policy"] in ("fresh2", "fresh2_left", "lsq_sample") else 0
                    row.update(probe_requests=str(probes), probe_replies=str(probes),
                               status_messages=str(int(row["messages"]) - 2*probes))
                for key, value in row.items():
                    if key in INTEGERS or key == "age_correct": row[key] = int(value)
                    elif key not in TEXT and key != "suite": row[key] = float(value)
                rows.append(row)
    keys = {(r["suite"], r["policy"], r["dist"], r["prediction"], r["timing"],
             r["ties"], r["overtime"], r["age_correct"], r["n"], r["lambda"],
             r["interval"], r["scv"], r["pull_rate"], r["error_threshold"],
             r["completions"], r["seed"], r["sample_d"], r["sample_prob"],
             r["alpha"], r["horizon"], r["warm"]) for r in rows}
    if len(keys) != len(rows): raise ValueError("Duplicate seed-policy-setting rows")
    a.output.mkdir(parents=True, exist_ok=True)
    with (a.output / "seed_results.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, ["suite", "age_correct", *FIELDS]); w.writeheader(); w.writerows(rows)
    summary = summarize(rows)
    with (a.output / "summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(dict.fromkeys(k for row in summary for k in row))); w.writeheader(); w.writerows(summary)
    render(summary, a.output)
    print(f"Merged {len(rows)} runs across {len(a.folders)} folders into {a.output}")


if __name__ == "__main__": main()
