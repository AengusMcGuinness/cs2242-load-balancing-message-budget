#!/usr/bin/env python3
"""Duration checks for every saved multiple-dispatcher configuration."""
import csv,math,statistics,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run_multi import FIELDS
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/full/multi_convergence';OUT.mkdir(parents=True,exist_ok=True)
binary=OUT/'sim_multi'
subprocess.run(['c++','-std=c++20','-O3',str(ROOT/'src/sim_multi.cpp'),'-o',str(binary)],check=True)
base=list(csv.DictReader((ROOT/'results/full/multi/summary.csv').open()))
seed_base=list(csv.DictReader((ROOT/'results/full/multi/per_seed.csv').open()))
lookup={(r['policy'],r['dispatchers'],r['target_budget']):r for r in seed_base}
all_rows=[];outcomes=[]

def run(spec):
    r,horizon,warm,seed=spec
    cmd=[str(binary),'--policy',r['policy'],'--dispatchers',r['dispatchers'],'--n',r['n'],
        '--lambda',r['lambda'],'--interval',r['interval'],'--horizon',str(horizon),'--warm',str(warm),'--seed',str(seed)]
    vals=subprocess.check_output(cmd,text=True).strip().split(',')
    return {**dict(zip(FIELDS,vals)),'target_budget':r['target_budget']}

for b in base:
    previous={k:float(b[k]) for k in ('mean','mean_se','p99','p99_se','queue_growth_flag')}
    r=lookup[b['policy'],b['dispatchers'],b['target_budget']]
    for multiplier in (2,4,8,16):
        horizon=float(b['horizon'])*multiplier;warm=float(b['warm'])*multiplier
        with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,[(r,horizon,warm,seed) for seed in range(1,11)]))
        all_rows.extend(rows);current={}
        for metric in ('mean','p99','early_queue','late_queue'):
            values=[float(x[metric]) for x in rows]
            current[metric]=statistics.mean(values);current[metric+'_se']=statistics.stdev(values)/math.sqrt(10)
        current['queue_growth_flag']=int(current['late_queue']>1.2*current['early_queue']+.2)
        overlap=all(abs(current[m]-previous[m])<=2.262*(current[m+'_se']+previous[m+'_se']) for m in ('mean','p99'))
        status='duration_check_pass' if overlap and not previous['queue_growth_flag'] and not current['queue_growth_flag'] else 'growth' if previous['queue_growth_flag'] and current['queue_growth_flag'] else 'continue'
        if status!='continue' or multiplier==16:
            outcomes.append({k:b[k] for k in ('policy','dispatchers','target_budget')}|dict(final_horizon=horizon,multiplier=multiplier,status=status if status!='continue' else 'unresolved_at_limit',final_flag=current['queue_growth_flag']))
            print(outcomes[-1],flush=True);break
        previous=current
with (OUT/'per_seed.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,all_rows[0]);w.writeheader();w.writerows(all_rows)
with (OUT/'outcomes.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,outcomes[0]);w.writeheader();w.writerows(outcomes)
