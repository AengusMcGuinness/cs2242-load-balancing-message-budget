#!/usr/bin/env python3
"""Audit every saved seed row and recompute summaries, without rerunning jobs."""
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_full import FIELDS, INTEGERS, METRICS, TEXT, summarize

for folder in map(Path, sys.argv[1:]):
    rows = []
    seen = set()
    for raw in csv.DictReader((folder / "seed_results.csv").open()):
        row = {k: int(v) if k in INTEGERS or k == "age_correct" else
               v if k in TEXT or k == "suite" else float(v) for k, v in raw.items()}
        assert all(math.isfinite(row[k]) for k in FIELDS if k not in TEXT)
        assert row["messages"] == sum(row[k] for k in ("probe_requests", "probe_replies", "status_messages"))
        assert math.isclose(row["messages_per_job"], row["messages"] / row["jobs"], rel_tol=1e-10, abs_tol=1e-10)
        if row["policy"] == "lsq_sample_d":
            assert row["sample_prob"] == 1
            assert row["messages"] == 2 * row["sample_d"] * row["jobs"]
        identity = (row["suite"],) + tuple(row[k] for k in FIELDS[:18]) + (row["sample_d"], row["age_correct"])
        # The first 18 fields include the seed and all original parameters.
        assert identity not in seen, (folder, identity)
        seen.add(identity); rows.append(row)
    expected = summarize(rows)
    actual = list(csv.DictReader((folder / "summary.csv").open()))
    assert len(actual) == len(expected)
    for saved, computed in zip(actual, expected):
        assert int(saved["seeds"]) == 10
        for k, v in computed.items():
            if isinstance(v, (float, int)):
                assert math.isclose(float(saved[k]), v, rel_tol=1e-12, abs_tol=1e-12), (folder, k)
            else: assert saved[k] == v
    print(f"Audited {len(rows)} seed rows and {len(expected)} summary cells in {folder}")
