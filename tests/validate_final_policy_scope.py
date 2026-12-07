#!/usr/bin/env python3
"""Check final frontier selection and explicitly requested historical analysis."""
import csv
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
base = dict(n=32, **{'lambda': 0.9}, dist='exp', scv=1, prediction='exact',
            horizon=100, warm=10, timing='sync', age_correct=0,
            queue_growth_flag=0, duration_status='duration_check_pass',
            interval=2, sample_prob=0.1, sample_d=1, pull_rate=1,
            mean_se=0.01, p99_se=0.01)
# Both earlier variants beat the current policies at lower communication costs.
# Filtering an old frontier would lose the current policies that must reappear.
cases = [('random', 0, 10), ('pull_rcpb', 0.5, 3), ('jiq', 1, 2),
         ('lsq_sample_d', 2, 1.5), ('pull', 0.01, 1),
         ('lsq_sample', 0.02, 0.8), ('ll_total', 0, 0.1)]
rows = [dict(base, policy=policy, messages_per_job=cost, mean=mean, p99=2*mean)
        for policy, cost, mean in cases]
with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    source, output = folder/'summary.csv', folder/'frontier.csv'
    with source.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, rows[0]); writer.writeheader(); writer.writerows(rows)
    digest = hashlib.sha256(source.read_bytes()).digest()

    def run(*flags):
        subprocess.run([sys.executable, str(ROOT/'scripts/frontier.py'), str(source),
                        '--output', str(output), *flags], check=True, capture_output=True)
        with output.open() as stream:
            result = list(csv.DictReader(stream))
        return {metric: {r['rule'].split()[0] for r in result if r['metric']==metric}
                for metric in ('mean', 'p99')}

    current = {'random', 'pull_rcpb', 'jiq', 'lsq_sample_d'}
    assert run() == {'mean': current, 'p99': current}
    historical = {'random', 'pull_suppressed', 'lsq_prob_one'}
    assert run('--include-legacy') == {'mean': historical, 'p99': historical}
    assert hashlib.sha256(source.read_bytes()).digest() == digest
print('Validated final exclusions, restored current frontier candidates, faithful protocols, and historical opt-in')
