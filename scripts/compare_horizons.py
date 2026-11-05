#!/usr/bin/env python3
"""Compare every summary cell with a rerun at twice the horizon and warm-up.

A cell passes when the doubled-run mean and p99 each differ from the original
by at most the sum of the two 95% t half-widths (2.262 x SE for ten seeds),
and neither run has a queue-growth flag. This is one doubling step of the
proposal's stopping rule, applied to the whole grid.
"""
import argparse
import csv
from pathlib import Path

KEY = ("suite", "policy", "dist", "prediction", "timing", "ties", "overtime",
       "age_correct", "n", "lambda", "interval", "scv", "alpha", "sample_prob",
       "pull_rate", "error_threshold", "completions", "sample_d")
T = 2.262


def load(paths):
    rows = {}
    for path in paths:
        for r in csv.DictReader(path.open()):
            rows[tuple(r.get(k, "2") for k in KEY)] = r
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", type=Path, nargs="+", required=True)
    p.add_argument("--doubled", type=Path, nargs="+", required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    base, doubled = load(a.base), load(a.doubled)
    out = []
    for key, d in doubled.items():
        b = base[key]
        if float(d["horizon"]) != 2 * float(b["horizon"]):
            raise ValueError(f"Horizon is not doubled for {key}")
        row = dict(zip(KEY, key))
        ok = b["queue_growth_flag"] == "0" and d["queue_growth_flag"] == "0"
        for m in ("mean", "p99"):
            delta = float(d[m]) - float(b[m])
            allowed = T * (float(b[m + "_se"]) + float(d[m + "_se"]))
            row |= {f"{m}_base": b[m], f"{m}_doubled": d[m], f"{m}_change": delta,
                    f"{m}_allowed": allowed}
            ok &= abs(delta) <= allowed
        row |= {"flag_base": b["queue_growth_flag"], "flag_doubled": d["queue_growth_flag"],
                "stable": int(ok)}
        out.append(row)
    with a.output.open("w", newline="") as f:
        w = csv.DictWriter(f, out[0].keys()); w.writeheader(); w.writerows(out)
    stable = sum(r["stable"] for r in out)
    print(f"{stable}/{len(out)} cells stable after one doubling; saved {a.output}")


if __name__ == "__main__": main()
