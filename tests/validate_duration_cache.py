#!/usr/bin/env python3
"""A complete small duration audit must resume without changing its results."""
import csv,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from run_full import run_case,summarize,FIELDS
with tempfile.TemporaryDirectory() as d:
    d=Path(d);binary=d/'sim_full'
    subprocess.run(['c++','-std=c++20','-O3',str(ROOT/'src/sim_full.cpp'),'-o',str(binary)],check=True)
    base=dict(n=4,lam=.7,dist='exp',prediction='exact',horizon=200,warm=40)
    rows=[{**run_case(binary,base,dict(policy='round_robin'),seed),'suite':'test'} for seed in range(1,11)]
    source=d/'base.csv';cache=d/'seeds.csv';summary=summarize(rows)
    with source.open('w',newline='') as f:
        w=csv.DictWriter(f,summary[0]);w.writeheader();w.writerows(summary)
    with cache.open('w',newline='') as f:
        w=csv.DictWriter(f,['suite','age_correct',*FIELDS]);w.writeheader();w.writerows(rows)
    command=[sys.executable,str(ROOT/'scripts/final_convergence.py'),'--sources',str(source),'--cache',str(cache),'--binary',str(binary),'--output',str(d/'out'),'--workers','2']
    subprocess.run(command,check=True)
    before={name:(d/'out'/name).read_bytes() for name in ('outcomes.csv','seed_results.csv','summary.csv')}
    subprocess.run(command,check=True)
    assert all(before[name]==(d/'out'/name).read_bytes() for name in before)
    outcomes=list(csv.DictReader((d/'out/outcomes.csv').open()))
    assert len(outcomes)==1 and outcomes[0]['status'] in ('duration_check_pass','growth','unresolved_at_limit')
print('Validated complete duration audit and cache replay')
