#!/usr/bin/env python3
"""Check the largest Figure 4 residual with an independent service engine."""
import csv,math,statistics,subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/full/time_based_reference';OUT.mkdir(parents=True,exist_ok=True)
binary=OUT/'sim'
subprocess.run(['c++','-std=c++20','-O3','-Wall','-Wextra','-pedantic',str(ROOT/'src/time_based_reference.cpp'),'-o',str(binary)],check=True)
def run(spec):
    interval,seed=spec
    vals=subprocess.check_output([str(binary),str(interval),str(seed)],text=True).strip().split(',')
    return dict(interval=float(vals[0]),seed=int(vals[1]),mean=float(vals[2]),jobs=int(vals[3]),n=100,load=.9,horizon=50000,warm=5000)
with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,[(t,s) for t in (10,25) for s in range(1,11)]))
with (OUT/'per_seed.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
main=list(csv.DictReader((ROOT/'results/full/fig4_exact/summary.csv').open()));summary=[]
for interval in (10,25):
    vals=[r['mean'] for r in rows if r['interval']==interval]
    r=next(r for r in main if r['policy']=='time_based' and float(r['interval'])==interval)
    mean=statistics.mean(vals);half=2.262*statistics.stdev(vals)/math.sqrt(10)
    allowed=half+2.262*float(r['mean_se']);difference=mean-float(r['mean'])
    summary.append(dict(interval=interval,reference_mean=mean,reference_half_width=half,main_mean=float(r['mean']),main_half_width=2.262*float(r['mean_se']),difference=difference,allowed=allowed,ci_overlap=int(abs(difference)<=allowed)))
with (OUT/'comparison.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,summary[0]);w.writeheader();w.writerows(summary)
print(summary)
