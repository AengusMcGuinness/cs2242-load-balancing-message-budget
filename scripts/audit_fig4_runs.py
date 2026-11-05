#!/usr/bin/env python3
"""Bounded Figure 4 audit: paired sampling conventions and response censoring."""
import csv
import io
import math
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/full/fig4_audit';OUT.mkdir(parents=True,exist_ok=True)
binary=OUT/'sim'
subprocess.run(['c++','-std=c++20','-O3','-Wall','-Wextra','-pedantic',str(ROOT/'src/fig4_audit.cpp'),'-o',str(binary)],check=True)
cases=[('stale2',t,seed) for t in (2,10,25) for seed in range(1,11)]
cases += [('time_based',25,seed) for seed in range(1,11)]

def run(case):
    output=subprocess.check_output([str(binary),*map(str,case)],text=True)
    return list(csv.DictReader(io.StringIO(output)))

with ThreadPoolExecutor(max_workers=2) as pool:
    rows=[r for group in pool.map(run,cases) for r in group]
with (OUT/'per_seed.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)

def interval(values):
    return statistics.mean(values),2.262*statistics.stdev(values)/math.sqrt(len(values))

summary=[]
for policy,t in [('stale2',t) for t in (2,10,25)]+[('time_based',25)]:
    group=[r for r in rows if r['policy']==policy and float(r['interval'])==t]
    conventions=('with_replacement','without_replacement') if policy=='stale2' else ('with_replacement',)
    for convention in conventions:
        data=[r for r in group if r['sampling']==convention]
        item=dict(policy=policy,interval=t,sampling=convention,seeds=len(data))
        for metric in ('mean','p99','completed_arrival_mean','censored_arrival_mean'):
            item[metric],item[metric+'_half_width']=interval([float(r[metric]) for r in data])
        for metric in ('completed_arrival_mean','censored_arrival_mean'):
            item[metric+'_change'],item[metric+'_change_half_width']=interval([float(r[metric])-float(r['mean']) for r in data])
        item['unfinished_jobs_mean']=statistics.mean(float(r['unfinished_measured_jobs']) for r in data)
        item['duplicate_fraction']=statistics.mean(float(r['duplicate_candidates'])/float(r['jobs']) for r in data)
        if convention=='without_replacement':
            paired={r['seed']:r for r in group if r['sampling']=='with_replacement'}
            item['sampling_change'],item['sampling_change_half_width']=interval([float(r['mean'])-float(paired[r['seed']]['mean']) for r in data])
        summary.append(item)
with (OUT/'summary.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(dict.fromkeys(k for r in summary for k in r)));w.writeheader();w.writerows(summary)
print(f'Saved {len(rows)} seed rows and {len(summary)} summaries in {OUT}')
