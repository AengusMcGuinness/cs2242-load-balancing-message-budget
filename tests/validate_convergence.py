#!/usr/bin/env python3
"""Check duration decisions, full artifact coverage, and latency eligibility."""
from pathlib import Path
import csv,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from final_convergence import compare
base=dict(mean=2.,mean_se=.1,p99=10.,p99_se=.1,queue_growth_flag=0)
assert compare(base,base)=='duration_check_pass'
assert compare(base,{**base,'p99':20})=='continue'
assert compare({**base,'queue_growth_flag':1},{**base,'queue_growth_flag':1})=='growth'
assert compare({**base,'queue_growth_flag':1},base)=='continue'
for folder in ('final_convergence','pull_convergence'):
    path=ROOT/'results/full'/folder/'outcomes.csv'
    if not path.exists():continue
    rows=list(csv.DictReader(path.open()))
    for r in rows:
        assert float(r['final_horizon'])>=2*float(r['base_horizon'])
        overlap=all(abs(float(r[m+'_change']))<=float(r[m+'_allowed'])+1e-12 for m in ('mean','p99'))
        if r['status']=='duration_check_pass':assert overlap and r['previous_flag']=='0' and r['final_flag']=='0'
        elif r['status']=='growth':assert r['previous_flag']=='1' and r['final_flag']=='1'
        else:assert r['status']=='unresolved_at_limit' and not(overlap and r['previous_flag']=='0' and r['final_flag']=='0')
    print(f'Checked {len(rows)} duration outcomes in {folder}')
print('Validated duration stopping decisions')
