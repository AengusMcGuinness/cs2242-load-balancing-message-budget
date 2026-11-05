#!/usr/bin/env python3
"""Verify that evaluator shortcuts preserve all existing CSV fields exactly."""
import subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
    old=Path(d)/'old';new=Path(d)/'new'
    source=subprocess.check_output(['git','show','da76156:src/sim_full.cpp'],cwd=ROOT,text=True)
    subprocess.run(['c++','-std=c++20','-O3','-x','c++','-','-o',str(old)],input=source,text=True,check=True)
    subprocess.run(['c++','-std=c++20','-O3',str(ROOT/'src/sim_full.cpp'),'-o',str(new)],check=True)
    policies=('random','round_robin','fresh2','fresh2_left','stale2','record_insert','ri2','time_based','jiq','pull','jiq_ri','lsq_sample','lsq_sample_d','ll_total','ll_none','ll_updated','ll_error','count_report','msr_dt','msr_et')
    for n in (2,3,100):
        for dist in ('exp','lognormal','bounded_pareto'):
            for policy in policies:
                args=['--policy',policy,'--n',str(n),'--lambda','.95','--horizon','50','--warm','10','--dist',dist,'--scv','64','--prediction','exp','--seed','7']
                assert subprocess.check_output([str(old),*args])==subprocess.check_output([str(new),*args]),(n,dist,policy)
print('Validated exact preservation of all 35 CSV fields across 180 evaluator cases')
