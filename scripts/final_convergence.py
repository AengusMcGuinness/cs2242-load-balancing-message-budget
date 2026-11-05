#!/usr/bin/env python3
"""Apply duration doubling to every published single-dispatcher cell.

Stop on two adjacent unflagged durations whose mean AND p99 changes fit
within the sums of their 95% half-widths, or two adjacent growth flags.
An explicit maximum multiplier bounds runs that remain inconclusive.
Cached per-seed simulations are reused only for identical simulator inputs.
"""
import argparse
import threading
import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from run_full import FIELDS, INTEGERS, TEXT, run_case, summarize

PARAMS = ('policy','timing','ties','overtime','age_correct','interval','sample_prob',
          'pull_rate','error_threshold','completions','sample_d')
IDENTITY = ('suite','policy','dist','prediction','timing','ties','overtime','age_correct',
            'n','lambda','interval','scv','alpha','sample_prob','pull_rate','error_threshold',
            'completions','sample_d')


def typed(r):
    return {k: int(v) if k in INTEGERS or k in ('age_correct','seeds','queue_growth_flag','growth_seed_count')
            else v if k in TEXT or k=='suite' else float(v) for k,v in r.items() if v!=''}


def specification(r, multiplier=1, seed=1):
    base={k:r[k] for k in ('n','dist','scv','prediction','alpha')}
    base.update(lam=r['lambda'],horizon=r['horizon']*multiplier,warm=r['warm']*multiplier)
    if not r['policy'].startswith('ll_'): base['prediction']='exact'
    policy={k:r.get(k,2 if k=='sample_d' else 0) for k in PARAMS}
    return base,policy,seed


def task_key(spec): return json.dumps(spec,sort_keys=True)


def compare(previous,current):
    overlap=all(abs(current[m]-previous[m]) <= 2.262*(current[m+'_se']+previous[m+'_se']) for m in ('mean','p99'))
    if overlap and not previous['queue_growth_flag'] and not current['queue_growth_flag']: return 'duration_check_pass'
    if previous['queue_growth_flag'] and current['queue_growth_flag']: return 'growth'
    return 'continue'


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--sources',type=Path,nargs='+',required=True)
    p.add_argument('--cache',type=Path,nargs='*',default=[])
    p.add_argument('--binary',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--workers',type=int,default=12)
    p.add_argument('--max-multiplier',type=int,default=16)
    p.add_argument('--max-horizon',type=float,default=320000)
    a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=True)
    if a.max_multiplier < 2 or a.max_multiplier & (a.max_multiplier-1):
        raise ValueError('max-multiplier must be a power of two, at least two')
    cache={}
    checkpoint=a.output/'checkpoint.csv'
    for path in [*a.cache,*([checkpoint] if checkpoint.exists() else [])]:
        for raw in csv.DictReader(path.open()):
            raw.pop('task_key',None);r=typed(raw)
            if all(k in r for k in FIELDS): cache[task_key(specification(r,seed=r['seed']))]=r
    cases=[]
    for path in a.sources:
        for raw in csv.DictReader(path.open()):
            r=typed(raw);r.setdefault('sample_d',2)
            cases.append(dict(base=r,previous=r,multiplier=2))
    columns=['suite','age_correct',*FIELDS]
    completed=[]; extended=[]; total=0
    memory_condition=threading.Condition(); memory_in_use=0
    def bounded_run(spec):
        nonlocal memory_in_use
        base=spec[0]
        # Arrival vectors grow geometrically and coexist with response vectors.
        # Bound estimated concurrent simulation memory to five GiB.
        weight=min(5*1024**3,int(base['n']*base['lam']*base['horizon']*160)+16*1024**2)
        with memory_condition:
            memory_condition.wait_for(lambda:memory_in_use+weight<=5*1024**3)
            memory_in_use+=weight
        try:return run_case(a.binary.resolve(),*spec)
        finally:
            with memory_condition:memory_in_use-=weight;memory_condition.notify_all()

    with checkpoint.open('a',newline='') as f:
        writer=csv.DictWriter(f,columns)
        if f.tell()==0:writer.writeheader()
        while cases:
            tasks={}
            for case in cases:
                for seed in range(1,11):
                    spec=specification(case['base'],case['multiplier'],seed);k=task_key(spec)
                    if k not in cache:tasks[k]=spec
            print(f"{len(cases)} cells at multiplier {min(c['multiplier'] for c in cases)}; {len(tasks)} new simulations",flush=True)
            with ThreadPoolExecutor(max_workers=a.workers) as pool:
                futures={pool.submit(bounded_run,spec):k for k,spec in tasks.items()}
                for future in as_completed(futures):
                    k=futures[future];r=future.result();cache[k]=r;writer.writerow(r);f.flush();total+=1
                    if total%200==0:print(f'Completed {total} new duration runs',flush=True)
            remaining=[]
            for case in cases:
                b=case['base'];mult=case['multiplier']
                rows=[{**cache[task_key(specification(b,mult,seed))],'suite':b['suite'],'prediction':b['prediction']} for seed in range(1,11)]
                current=summarize(rows)[0];extended.extend(rows)
                status=compare(case['previous'],current)
                # Consume an already saved longer run before declaring an outcome.
                cached_next=all(task_key(specification(b,mult*2,seed)) in cache for seed in range(1,11))
                if cached_next or status=='continue' and mult<a.max_multiplier and b['horizon']*mult*2<=a.max_horizon:
                    remaining.append(dict(base=b,previous=current,multiplier=mult*2));continue
                if status=='continue':status='unresolved_at_limit'
                item={k:b[k] for k in IDENTITY}
                item.update(base_horizon=b['horizon'],previous_horizon=case['previous']['horizon'],
                    final_horizon=current['horizon'],multiplier=mult,status=status,
                    previous_flag=case['previous']['queue_growth_flag'],final_flag=current['queue_growth_flag'],
                    early_queue=current['early_queue'],late_queue=current['late_queue'])
                for metric in ('mean','p99'):
                    item[metric+'_diagnostic']=current[metric]
                    item[metric+'_change']=current[metric]-case['previous'][metric]
                    item[metric+'_allowed']=2.262*(current[metric+'_se']+case['previous'][metric+'_se'])
                completed.append(item)
            cases=remaining
            with (a.output/'outcomes.csv').open('w',newline='') as out:
                if completed:
                    w=csv.DictWriter(out,completed[0]);w.writeheader();w.writerows(completed)
        with (a.output/'seed_results.csv').open('w',newline='') as out:
            w=csv.DictWriter(out,columns);w.writeheader();w.writerows(extended)
        summary=summarize(extended)
        with (a.output/'summary.csv').open('w',newline='') as out:
            w=csv.DictWriter(out,summary[0]);w.writeheader();w.writerows(summary)
    from collections import Counter
    print(dict(Counter(r['status'] for r in completed)),flush=True)


if __name__=='__main__':main()
