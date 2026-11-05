#!/usr/bin/env python3
"""Validate the isolated audit data, pairing, replay summaries and raster fits."""
import csv
import hashlib
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/full/fig4_audit'
rows=list(csv.DictReader((OUT/'per_seed.csv').open()));assert len(rows)==70
groups=defaultdict(list)
for r in rows:
    assert (int(r['n']),float(r['load']),float(r['horizon']),float(r['warm']))==(100,.9,50000,5000)
    assert int(r['messages'])==100*(45000/float(r['interval'])+1)
    assert 0<int(r['unfinished_measured_jobs'])<int(r['jobs'])
    assert float(r['completed_arrival_mean'])<=float(r['mean'])
    assert float(r['censored_arrival_mean'])<=float(r['mean'])
    if r['sampling']=='without_replacement':assert int(r['duplicate_candidates'])==0
    else:assert .009<float(r['duplicate_candidates'])/int(r['jobs'])<.011
    groups[r['policy'],r['interval'],r['sampling']].append(r)
assert len(groups)==7
for group in groups.values():assert {int(r['seed']) for r in group}==set(range(1,11))
for t in ('2','10','25'):
    first={r['seed']:r for r in groups['stale2',t,'with_replacement']}
    for r in groups['stale2',t,'without_replacement']:
        assert r['jobs']==first[r['seed']]['jobs'] and r['messages']==first[r['seed']]['messages']

def check(values,mean,half):
    assert math.isclose(statistics.mean(values),float(mean),rel_tol=1e-12,abs_tol=1e-12)
    assert math.isclose(2.262*statistics.stdev(values)/math.sqrt(10),float(half),rel_tol=1e-12,abs_tol=1e-12)

for summary in csv.DictReader((OUT/'summary.csv').open()):
    data=groups[summary['policy'],summary['interval'],summary['sampling']]
    for metric in ('mean','p99','completed_arrival_mean','censored_arrival_mean'):
        check([float(r[metric]) for r in data],summary[metric],summary[metric+'_half_width'])
    for metric in ('completed_arrival_mean','censored_arrival_mean'):
        check([float(r[metric])-float(r['mean']) for r in data],summary[metric+'_change'],summary[metric+'_change_half_width'])
    if summary['sampling']=='without_replacement':
        before={r['seed']:r for r in groups['stale2',summary['interval'],'with_replacement']}
        check([float(r['mean'])-float(before[r['seed']]['mean']) for r in data],summary['sampling_change'],summary['sampling_change_half_width'])
fits=defaultdict(list)
for r in csv.DictReader((OUT/'raster_fits.csv').open()):fits[r['policy'],r['interval']].append(float(r['estimate']))
assert len(fits)==8 and all(len(v)==9 for v in fits.values())
for r in csv.DictReader((OUT/'raster_extraction.csv').open()):
    values=fits[r['policy'],r['interval']]
    assert float(r['method_min'])==min(values) and float(r['method_max'])==max(values)
    assert float(r['raster_estimate'])==statistics.median(values)
    assert math.isclose(float(r['raster_minus_vector']),float(r['raster_estimate'])-float(r['legacy_vector_estimate']),abs_tol=1e-12)
old=json.loads((ROOT/'results/full/fig4_digitized/extraction.json').read_text())
new=json.loads((OUT/'raster_method.json').read_text());assert old['sha256']==new['sha256']
journal=defaultdict(list)
for r in csv.DictReader((OUT/'journal_fits.csv').open()):journal[r['policy']].append(float(r['estimate']))
assert len(journal)==5 and all(len(v)==9 for v in journal.values())
for r in csv.DictReader((OUT/'journal_extraction.csv').open()):
    values=journal[r['policy']]
    assert float(r['journal_raster_estimate'])==statistics.median(values)
    assert float(r['method_min'])==min(values) and float(r['method_max'])==max(values)
    if r['author_raster_estimate']:
        assert math.isclose(float(r['journal_minus_author']),float(r['journal_raster_estimate'])-float(r['author_raster_estimate']),abs_tol=1e-12)
manifest=json.loads((OUT/'manifest.json').read_text())
for group in ('source_sha256','data_sha256','prior_anchors_sha256'):
    for name,digest in manifest[group].items():
        data=(ROOT/name).read_bytes()
        if name.endswith('.csv'):data=data.replace(b'\r\n',b'\n')
        assert hashlib.sha256(data).hexdigest()==digest,name
print('Validated 70 seed rows, paired effects, censoring summaries, 117 raster fits and audit hashes')
