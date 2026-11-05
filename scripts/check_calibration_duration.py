#!/usr/bin/env python3
"""Preserve held-out seeds 6..15 and check the original calibrated policies."""
import csv,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run_full import run_case,summarize,FIELDS
from final_convergence import compare
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/full/calibration_convergence';OUT.mkdir(parents=True,exist_ok=True)
binary=OUT/'sim_full'
subprocess.run(['c++','-std=c++20','-O3',str(ROOT/'src/sim_full.cpp'),'-o',str(binary)],check=True)
original=list(csv.DictReader((ROOT/'results/full/trigger_calibration_lognormal16_exp.csv').open()))
all_rows=[];summaries=[];outcomes=[]
for r in original:
    previous=None
    for multiplier in (1,2,4,8,16):
        base=dict(n=int(r['n']),lam=float(r['lam']),dist=r['dist'],scv=float(r['scv']),prediction=r['prediction'],horizon=float(r['horizon'])*multiplier,warm=float(r['warm'])*multiplier)
        policy=dict(policy=r['policy'],error_threshold=float(r['threshold']),interval=float(r['interval']))
        with ThreadPoolExecutor(max_workers=2) as pool:
            rows=list(pool.map(lambda seed:run_case(binary,base,policy,seed),range(6,16)))
        for row in rows:row['suite']='heldout'
        all_rows.extend(rows);current=summarize(rows)[0];summaries.append(current)
        status=compare(previous,current) if previous else 'continue'
        if status!='continue' or multiplier==16:
            outcomes.append(dict(policy=r['policy'],status=status if status!='continue' else 'unresolved_at_limit',final_horizon=current['horizon'],seed_start=6,seed_end=15));print(outcomes[-1],flush=True);break
        previous=current
for filename,rows in (('per_seed.csv',all_rows),('summary.csv',summaries),('outcomes.csv',outcomes)):
    with (OUT/filename).open('w',newline='') as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
