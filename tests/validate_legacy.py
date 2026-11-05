#!/usr/bin/env python3
"""The new counters and policy must leave every historical policy unchanged."""
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "8a2cd8e665d9f37b478566e784990652561875fd"
with tempfile.TemporaryDirectory() as temporary:
    old = Path(temporary) / "before"
    new = Path(temporary) / "after"
    source = subprocess.check_output(["git", "show", BASE + ":src/sim_full.cpp"], cwd=ROOT, text=True)
    subprocess.run(["c++", "-std=c++20", "-O3", "-x", "c++", "-", "-o", str(old)], input=source, text=True, check=True)
    subprocess.run(["c++", "-std=c++20", "-O3", str(ROOT / "src/sim_full.cpp"), "-o", str(new)], check=True)
    policies = ("random", "round_robin", "fresh2", "fresh2_left", "stale2", "record_insert",
                "ri2", "time_based", "jiq", "pull", "jiq_ri", "lsq_sample", "ll_total",
                "ll_none", "ll_updated", "ll_error", "count_report", "msr_dt", "msr_et")
    for dist in ("exp", "lognormal", "bounded_pareto"):
        for policy in policies:
            args = ["--policy", policy, "--dist", dist, "--scv", "16", "--prediction", "exp",
                    "--n", "32", "--horizon", "300", "--warm", "50", "--seed", "3"]
            before = subprocess.check_output([str(old), *args], text=True).strip().split(",")
            after = subprocess.check_output([str(new), *args], text=True).strip().split(",")
            assert before == after[:len(before)], (dist, policy, before, after)
print("Validated all 19 historical policies unchanged across three service distributions")
