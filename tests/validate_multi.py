#!/usr/bin/env python3
"""The one-dispatcher extension must reproduce the original policy exactly."""
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory() as temporary:
    original = Path(temporary) / "sim_full"
    multiple = Path(temporary) / "sim_multi"
    for source, binary in (("sim_full.cpp", original), ("sim_multi.cpp", multiple)):
        subprocess.run(["c++", "-std=c++20", "-O3", str(ROOT / "src" / source),
                        "-o", str(binary)], check=True)
    common = ["--n", "32", "--lambda", "0.9", "--horizon", "1000",
              "--warm", "100", "--interval", "10", "--seed", "3"]
    for full_policy, multi_policy in (("random", "random"), ("fresh2", "fresh2"),
                                      ("ri2", "local_ri2"),
                                      ("record_insert", "local_ri_all")):
        a = subprocess.check_output([str(original), "--policy", full_policy, *common],
                                    text=True).strip().split(",")
        b = subprocess.check_output([str(multiple), "--policy", multi_policy,
                                     "--dispatchers", "1", *common],
                                    text=True).strip().split(",")
        for x, y in ((a[18], b[10]), (a[19], b[11]), (a[21], b[13]), (a[22], b[14])):
            if abs(float(x) - float(y)) > 1e-9:
                raise AssertionError(f"{full_policy} differs in one-dispatcher model: {x} vs {y}")
print("Validated all one-dispatcher policy anchors")
