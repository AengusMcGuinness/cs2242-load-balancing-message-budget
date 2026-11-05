#!/usr/bin/env python3
"""Publish latest duration results with explicit eligibility for latency plots."""
import argparse,csv,json
from pathlib import Path
from collections import Counter
from final_convergence import typed,IDENTITY
ROOT=Path(__file__).resolve().parents[1]
F=ROOT/'results/full'
SOURCES=('heavy_full_grid','heavy_sparse_all','exponential_all','sparse_all','lsq_faithful','variants','ties_large','fig4_exact','pull_published')

def identity(r):return tuple(r.get(k,2 if k=='sample_d' else 0) for k in IDENTITY)

def main():
    outcome={};latest={}
    for folder in ('final_convergence','pull_convergence'):
        for raw in csv.DictReader((F/folder/'outcomes.csv').open()):
            r={k:v if k=='status' else typed({k:v})[k] for k,v in raw.items()}
            outcome[identity(r)]=r
        for raw in csv.DictReader((F/folder/'summary.csv').open()):
            r=typed(raw);latest[identity(r),r['horizon']]=r
    totals={}
    for source in SOURCES:
        reviewed=[]
        for raw in csv.DictReader((F/source/'summary.csv').open()):
            base=typed(raw);base.setdefault('sample_d',2)
            result=outcome[identity(base)]
            r=dict(latest[identity(base),result['final_horizon']])
            r.update(duration_status=result['status'],base_horizon=base['horizon'])
            if result['status']=='duration_check_pass':assert not r['queue_growth_flag']
            reviewed.append(r)
        out=F/'final_reviewed'/source;out.mkdir(parents=True,exist_ok=True)
        with (out/'summary.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,reviewed[0]);w.writeheader();w.writerows(reviewed)
        totals[source]=dict(Counter(r['duration_status'] for r in reviewed))
    # RCPB never reads predictions. Repeat labels for equal-information
    # comparisons with work-aware policies, without adding independent seeds.
    expanded=[]
    for raw in csv.DictReader((F/'final_reviewed/pull_published/summary.csv').open()):
        r=typed(raw)
        for prediction in (('exact',) if r['dist']=='exp' else ('exact','alpha','exp')):
            expanded.append({**r,'prediction':prediction})
    dest=F/'final_reviewed/pull_by_prediction';dest.mkdir(exist_ok=True)
    with (dest/'summary.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,expanded[0]);w.writeheader();w.writerows(expanded)
    (F/'final_reviewed/coverage.json').write_text(json.dumps(totals,indent=2)+'\n')
    print(json.dumps(totals,indent=2))


if __name__=='__main__':main()
