#!/usr/bin/env python3
"""Measure distinct-worker ties after warm-up and work error by report age."""
import csv,io,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run_full import option_args

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/full/diagnostics_final';OUT.mkdir(parents=True,exist_ok=True)
binary=OUT/'sim_diagnostics'
subprocess.run(['c++','-std=c++20','-O3','-Wall','-Wextra','-pedantic',str(ROOT/'src/diagnostics.cpp'),'-o',str(binary)],check=True)
cases=[]
for policy in ('record_insert','stale2','fresh2','fresh2_left','jiq','time_based','lsq_sample','lsq_sample_d'):
    for seed in range(1,11):cases.append((dict(n=100,lam=.9,dist='exp',prediction='exact',horizon=8000,warm=800),dict(policy=policy,interval=10,sample_prob=1 if policy=='lsq_sample_d' else 1/18),seed))
for prediction in ('alpha','exp'):
    for policy,interval in (('ll_total',2),('ll_total',10),('ll_updated',10),('ll_none',10)):
        for seed in range(1,11):cases.append((dict(n=32,lam=.9,dist='lognormal',scv=16,prediction=prediction,horizon=10000,warm=2000),dict(policy=policy,interval=interval),seed))

def run(spec):
    base,policy,seed=spec
    text=subprocess.check_output([str(binary),*option_args(base,policy,seed)],text=True)
    return [{**base,**policy,'seed':seed,**r} for r in csv.DictReader(io.StringIO(text))]
with ThreadPoolExecutor(max_workers=2) as pool:rows=[r for group in pool.map(run,cases) for r in group]
columns=list(dict.fromkeys(k for r in rows for k in r))
with (OUT/'per_seed.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,columns);w.writeheader();w.writerows(rows)
print(f'Saved {len(rows)} diagnostic rows from {len(cases)} paired runs')
