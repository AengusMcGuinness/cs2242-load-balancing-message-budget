#!/usr/bin/env python3
"""Check full-grid coverage, checkpoint replay and count-only prediction reuse."""
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_full import manifest, run_case

cases = manifest("heavy", True)
assert len(cases) == 144
assert { (b["n"], b["lam"]) for _, b, _ in cases } == {
    (n, lam) for n in (32, 100) for lam in (.7, .9, .95)}
assert all(len(policies) == 41 for _, _, policies in cases)
assert len(manifest("ties")) == 6
with tempfile.TemporaryDirectory() as temporary:
    output = Path(temporary)
    command = [sys.executable, str(ROOT / "scripts/run_full.py"), "--mode", "lsq", "--case", "1",
               "--quick", "--seeds", "2", "--workers", "2", "--no-plots", "--output", str(output)]
    subprocess.run(command, check=True)
    before = (output / "seed_results.csv").read_bytes()
    subprocess.run([*command, "--resume"], check=True)
    assert before == (output / "seed_results.csv").read_bytes()
    rows = list(csv.DictReader((output / "seed_results.csv").open()))
    assert len(rows) == 16
    for row in rows:
        assert int(row["messages"]) == sum(int(row[k]) for k in
            ("probe_requests", "probe_replies", "status_messages"))
        if row["policy"] == "lsq_sample_d":
            assert int(row["messages"]) == 2 * int(row["sample_d"]) * int(row["jobs"])
    for invalid in (("--sample-d", "0"), ("--sample-d", "33"),
                    ("--sample-prob", ".5"), ("--age-correct", "1")):
        rejected = subprocess.run([str(output / "sim_full"), "--policy", "lsq_sample_d",
                                   "--n", "32", *invalid], capture_output=True)
        assert rejected.returncode != 0
    base = dict(n=32, lam=.9, dist="lognormal", scv=16, horizon=200, warm=20)
    for policy in ("lsq_sample_d", "pull", "record_insert"):
        exact = run_case(output / "sim_full", {**base, "prediction": "exact"}, {"policy": policy}, 1)
        noisy = run_case(output / "sim_full", {**base, "prediction": "exp"}, {"policy": policy}, 1)
        assert all(exact[k] == v for k, v in noisy.items() if k != "prediction")
print("Validated full-grid coverage, checkpoint replay, and prediction-independent reuse")
