#!/usr/bin/env python3
"""Summarize diagnostics with seeds, rather than worker observations, as units."""
import csv,statistics,math,os
from pathlib import Path
from collections import defaultdict
from scipy.stats import t
ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'results/full/diagnostics_final'
raw=list(csv.DictReader((p/'per_seed.csv').open()));groups=defaultdict(list)
labels=('n','lam','dist','prediction','policy','interval','kind','bucket')
for r in raw:groups[tuple(r[k] for k in labels)].append(r)
output=[]
for key,rows in groups.items():
    item=dict(zip(labels,key));item['lambda']=item.pop('lam');item['seeds_present']=len(rows)
    work=item['policy'].startswith('ll_')
    for field in ('mean_error','selected_error','mean_age'):
        vals=[float(r[field]) for r in rows]
        item[field]=statistics.mean(vals) if work else ''
        item[field+'_half_width']=float(t.ppf(.975,len(vals)-1))*statistics.stdev(vals)/math.sqrt(len(vals)) if work and len(vals)>1 else ''
    if item['kind']=='overall':
        item['distinct_score_tie_rate']=statistics.mean(float(r['score_ties'])/float(r['score_decisions']) for r in rows) if all(float(r['score_decisions'])>0 for r in rows) else ''
        item['uniform_multiple_rate']=statistics.mean(float(r['uniform_multiple'])/float(r['measured_arrivals']) for r in rows)
        item['legacy_tie_rate']=statistics.mean(float(r['legacy_tie_rate']) for r in rows)
    output.append(item)
with (p/'summary.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,list(dict.fromkeys(k for r in output for k in r)));w.writeheader();w.writerows(output)
os.environ.setdefault('MPLCONFIGDIR',str(p/'.mplconfig'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
for ax,pred in zip(axes,('alpha','exp')):
    for policy,interval in (('ll_total','2'),('ll_total','10'),('ll_updated','10')):
        rows=sorted((r for r in output if r['kind']=='age' and r['prediction']==pred and r['policy']==policy and r['interval']==interval),key=lambda r:int(r['bucket']))
        ax.errorbar([r['mean_age'] for r in rows],[r['mean_error'] for r in rows],yerr=[r['mean_error_half_width'] or 0 for r in rows],marker='o',capsize=2,label=policy+' T='+interval if policy=='ll_total' else policy)
    ax.set(xscale='log',yscale='log',xlabel='Time since report (mean within age band)',ylabel='Mean absolute error across workers',title=pred+' prediction noise');ax.grid(alpha=.2)
axes[1].legend(fontsize=7);fig.tight_layout();fig.savefig(ROOT/'docs/figures/report_age_error.pdf');plt.close(fig)
print(f'Saved {len(output)} diagnostic summary rows')
