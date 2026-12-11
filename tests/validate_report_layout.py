#!/usr/bin/env python3
"""Check the main display budget and compact tables against saved measurements."""
import csv
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
F = ROOT/'results/full'
main = (ROOT/'docs/final_results.tex').read_text()
appendix = (ROOT/'docs/report_appendix.tex').read_text()
main = '\n'.join(re.split(r'(?<!\\)%', line)[0] for line in main.splitlines())
appendix = '\n'.join(re.split(r'(?<!\\)%', line)[0] for line in appendix.splitlines())
assert main.count(r'\begin{figure}') == 2
assert main.count(r'\begin{table}') == 3
assert main.count('final_exponential.pdf') == 1
assert main.count('heavy_final_ratios.pdf') == 1
assert 'report_age_error.pdf' not in main
assert appendix.count('report_age_error.pdf') == 1
assert 'final_exponential.pdf' not in appendix and 'heavy_final_ratios.pdf' not in appendix
expected_support = {'coverage', 'sampling-audit', 'multi', 'ode',
                    'lsq', 'pull', 'exponential', 'prediction', 'ties', 'overdue',
                    'error', 'regret', 'heldout'}
BS = chr(92)
def labels(text):
    return re.findall(re.escape(BS+'label{')+'([^}]+)'+re.escape('}'), text)
assert {key[4:] for key in labels(appendix) if key.startswith('tab:')} == expected_support
all_labels = labels(main+appendix)
assert len(all_labels) == len(set(all_labels))


def data(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def rows(key, size):
    marker = BS+'label{tab:'+key+'}'
    assert main.count(marker)==1, key
    body = main.split(marker, 1)[1].split(BS+'toprule', 1)[1].split(BS+'bottomrule', 1)[0]
    result = [[cell.strip() for cell in line[:-2].split('&')]
              for line in body.splitlines() if line.endswith(BS*2)]
    assert len(result) == size, (key, result)
    return result


def matches(actual, reference):
    cost, mean, p99 = actual[-3:]
    assert abs(float(cost)-float(reference['messages_per_job'])) <= .0005001
    for cell, metric in ((mean, 'mean'), (p99, 'p99')):
        values = cell.strip('$').split(BS+'pm')
        assert len(values)==2, cell
        assert abs(float(values[0])-float(reference[metric])) <= .0050001
        assert abs(float(values[1])-2.262*float(reference[metric+'_se'])) <= .0050001


heavy = data(F/'final_reviewed/heavy_full_grid/summary.csv')
for row in rows('work-comparison', 4):
    prediction = {'Bounded': 'alpha', 'Exponential': 'exp'}[row[0]]
    policy = {'Periodic': 'll_total', 'Completion': 'll_updated'}[row[1]]
    reference = [r for r in heavy if r['n']=='32' and float(r['lambda'])==.9
                 and r['dist']=='lognormal' and float(r['scv'])==16
                 and r['prediction']==prediction and r['policy']==policy
                 and float(r['interval'])==(2 if policy=='ll_total' else 10)]
    assert len(reference)==1
    matches(row, reference[0])
variants = data(F/'final_reviewed/variants/summary.csv')
for row in rows('timing', 3):
    timing, age = {'Synchronized': ('sync', '0'), 'Staggered': ('staggered', '0'),
                   'Staggered + age correction': ('staggered', '1')}[row[0]]
    reference = [r for r in variants if r['suite']=='variants' and r['policy']=='record_insert'
                 and r['ties']=='random' and r['timing']==timing and r['age_correct']==age]
    assert len(reference)==1
    matches(row, reference[0])
heldout = data(F/'calibration_convergence/summary.csv')
for row in rows('trigger-comparison', 2):
    policy = {'Work-error trigger': 'll_error', 'Periodic work': 'll_total'}[row[0]]
    reference = max((r for r in heldout if r['policy']==policy), key=lambda r:float(r['horizon']))
    matches(row, reference)


# Check the assembled document, not merely the generated fragment labels.
files = ('report.tex', 'final_results.tex', 'prototype_results.tex', 'report_appendix.tex')
active = []
for name in files:
    text = (ROOT/'docs'/name).read_text()
    active.append('\n'.join(re.split(r'(?<!\\)%', line)[0] for line in text.splitlines()
                            if not line.startswith(BS+'newcommand')))
assembled = '\n'.join(active)
all_labels = labels(assembled)
assert len(all_labels) == len(set(all_labels))
refs = re.findall(r'\\(?:ref|eqref|autoref|pageref)\{([^}]+)\}', assembled)
assert not set(refs)-set(all_labels), set(refs)-set(all_labels)
bib = set(re.findall(r'\\bibitem\{([^}]+)\}', assembled))
cites = {key.strip() for match in re.finditer(r'\\(?:citp|cit|cite|citep|citet)(?:\[[^]]*\])?\{([^}]+)\}', assembled)
         for key in match.group(1).split(',')}
assert not cites-bib, cites-bib
for image in re.findall(r'\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}', assembled):
    assert (ROOT/'docs/figures'/image).is_file(), image
for filename in ('key_prompts_and_results.md', 'codex.md', 'gemini.md'):
    assert (ROOT/'docs/prompts'/filename).is_file(), filename

# Recompute all corrected hardware summaries directly from their seven raw runs.
import importlib.util
spec = importlib.util.spec_from_file_location('prototype_bench', ROOT/'dispatchers/scripts/run_benchmarks.py')
bench = importlib.util.module_from_spec(spec); spec.loader.exec_module(bench)
raw = data(ROOT/'dispatchers/results/raw_runs.csv')
saved = data(ROOT/'dispatchers/results/summary.csv')
computed = bench.summarize(raw)
assert len(raw)==329 and len(saved)==len(computed)==47
for observed, expected in zip(saved, computed):
    assert int(observed['seeds'])==7
    for key, value in expected.items():
        if isinstance(value, (float, int)):
            assert math.isclose(float(observed[key]), value, rel_tol=1e-10, abs_tol=1e-10), (observed['label'], key)
        else:
            assert observed[key]==value
prototype = (ROOT/'docs/prototype_results.tex').read_text()
body = prototype.split(BS+'label{tab:prototype}',1)[1].split(BS+'toprule',1)[1].split(BS+'bottomrule',1)[0]
prototype_rows = [[cell.strip() for cell in line[:-2].split('&')]
                  for line in body.splitlines() if line.endswith(BS*2)]
assert len(prototype_rows)==4
for row, policy in zip(prototype_rows, ('work_completion_ack','work_error_completion','work_periodic','work_overrun')):
    ref = next(r for r in saved if r['experiment']=='heavy_exp' and r['policy']==policy)
    assert abs(float(row[-3])-float(ref['protocol_msgs_per_rpc'])) <= .0005001
    for cell, metric in ((row[-2],'mean_us'),(row[-1],'p99_us')):
        center, half = cell.strip('$').split(BS+'pm')
        assert abs(float(center)-float(ref[metric])) <= .050001
        assert abs(float(half)-float(ref[metric+'_ci'])) <= .050001
print('Validated report references, citations, graphics, simulator tables, and all 329 prototype runs / 47 summaries.')
