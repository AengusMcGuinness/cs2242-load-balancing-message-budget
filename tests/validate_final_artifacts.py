#!/usr/bin/env python3
"""Audit complete duration coverage and current report eligibility."""
import csv,math,sys
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parents[1];F=ROOT/'results/full'
sys.path.insert(0,str(ROOT/'scripts'))
from final_convergence import typed,IDENTITY
from review_duration_results import SOURCES,identity
from frontier import SETTING,label,WORK,LEGACY_POLICIES

def outcomes(path):
    result={}
    for raw in csv.DictReader(path.open()):
        status=raw.pop('status');r=typed(raw);r['status']=status
        key=identity(r);assert key not in result
        result[key]=r
    return result

all_outcomes={}
for folder,names in (('final_convergence',SOURCES[:-1]),('pull_convergence',SOURCES[-1:])):
    actual=outcomes(F/folder/'outcomes.csv');expected={}
    for name in names:
        for raw in csv.DictReader((F/name/'summary.csv').open()):
            r=typed(raw);r.setdefault('sample_d',2);key=identity(r)
            assert key not in expected;expected[key]=r
    assert actual.keys()==expected.keys(),folder
    for k,r in actual.items():
        b=expected[k]
        assert r['base_horizon']==b['horizon']
        assert r['final_horizon']>=2*b['horizon']
        assert r['final_horizon']<=min(16*b['horizon'],320000)
    all_outcomes.update(actual)
    print(f'Complete duration coverage: {len(actual)} configurations in {folder}')
for name in SOURCES:
    for raw in csv.DictReader((F/'final_reviewed'/name/'summary.csv').open()):
        r=typed(raw);outcome=all_outcomes[identity(r)]
        assert r['horizon']==outcome['final_horizon']
        assert r['duration_status']==outcome['status']
        if r['duration_status']=='duration_check_pass':assert not r['queue_growth_flag']
longest={}
for source in (*SOURCES[:-1],'pull_by_prediction'):
    for r in csv.DictReader((F/'final_reviewed'/source/'summary.csv').open()):
        key=tuple(r[k] for k in SETTING)+(label(r),)
        if key not in longest or float(r['horizon'])>float(longest[key]['horizon']):longest[key]=r
for r in csv.DictReader((F/'frontier_final.csv').open()):
    assert not r['rule'].startswith(('lsq_prob_one ', 'pull_suppressed ')),r['rule']
    assert r['duration_status']=='duration_check_pass'
    latest=longest[tuple(r[k] for k in SETTING)+(r['rule'],)]
    assert float(r['horizon'])==float(latest['horizon'])
    assert latest['duration_status']=='duration_check_pass'
    assert latest['policy'] not in LEGACY_POLICIES
    assert math.isclose(float(r['messages_per_job']),float(latest['messages_per_job']))
    assert math.isclose(float(r['value']),float(latest[r['metric']]))
scope=defaultdict(Counter)
for key,r in longest.items():
    if r['policy'] in WORK and r['prediction']=='exact':continue
    counts=scope[key[:-1]]
    legacy=r['policy'] in LEGACY_POLICIES
    eligible=not legacy and r['duration_status']=='duration_check_pass' and r['queue_growth_flag']=='0'
    counts['eligible_rules']+=int(eligible)
    counts['omitted_rules']+=int(not eligible)
    counts['excluded_legacy_rules']+=int(legacy)
assert sum(c['excluded_legacy_rules'] for c in scope.values())>0
atlas=list(csv.DictReader((F/'final_reviewed/budget_atlas_index.csv').open()))
assert len(atlas)==150
assert [int(r['page']) for r in atlas]==list(range(1,151))
assert all(int(r['eligible_rules'])+int(r['omitted_rules'])>0 for r in atlas)
for r in atlas:
    expected=scope[tuple(r[k] for k in SETTING)]
    for column in ('eligible_rules','omitted_rules','excluded_legacy_rules'):
        assert int(r[column])==expected[column],(r,column,expected)
print('Validated final legacy exclusions and atlas eligibility counts; historical rows remain available')
for raw in csv.DictReader((F/'fig4_digitized/comparison.csv').open()):
    r={k:v if k=='policy' else float(v) for k,v in raw.items()}
    assert math.isclose(r['difference'],r['simulation_mean']-r['published_approx'],abs_tol=1e-12)
    assert int(r['within_reading_allowance'])==int(abs(r['difference'])<=r['reading_allowance']+r['simulation_half_width'])
reference=list(csv.DictReader((F/'time_based_reference/comparison.csv').open()))
assert {float(r['interval']) for r in reference}=={10,25}
for r in reference:
    assert int(r['ci_overlap'])==1
    assert abs(float(r['difference']))<=float(r['allowed'])
    assert math.isclose(float(r['difference']),float(r['reference_mean'])-float(r['main_mean']),abs_tol=1e-12)
for r in csv.DictReader((F/'calibration_convergence/per_seed.csv').open()):
    assert 6<=int(r['seed'])<=15
multi=list(csv.DictReader((F/'multi_convergence/outcomes.csv').open()))
assert len(multi)==28 and all(r['status']=='duration_check_pass' for r in multi)
print('Validated reviewed eligibility, figure residuals, held-out seed split and multiple-dispatcher coverage')
