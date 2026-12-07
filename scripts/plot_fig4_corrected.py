#!/usr/bin/env python3
"""Plot the manuscript comparison using audited distinct-worker two-choice data."""
import csv
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results/full'
POLICIES = ('random', 'stale2', 'time_based', 'record_insert')
LABELS = ('Random', 'Stale two-choice (distinct)', 'Time-based', 'Record insert')


def comparison_series():
    with (RESULTS / 'fig4_digitized/comparison.csv').open() as stream:
        archived = list(csv.DictReader(stream))
    with (RESULTS / 'fig4_audit/summary.csv').open() as stream:
        corrected = [r for r in csv.DictReader(stream)
                     if r['policy'] == 'stale2' and r['sampling'] == 'without_replacement']
    if len(corrected) != 3 or {float(r['interval']) for r in corrected} != {2, 10, 25}:
        raise ValueError('Expected distinct-worker audit results at T=2,10,25')
    published, simulated = {}, {}
    for policy in POLICIES:
        rows = sorted((r for r in archived if r['policy'] == policy),
                      key=lambda r: float(r['interval']))
        published[policy] = [(float(r['interval']), float(r['published_approx'])) for r in rows]
        if policy == 'stale2':
            simulated[policy] = sorted(
                (float(r['interval']), float(r['mean']), float(r['mean_half_width']))
                for r in corrected)
        else:
            simulated[policy] = [(float(r['interval']), float(r['simulation_mean']),
                                  float(r['simulation_half_width'])) for r in rows]
    return published, simulated


def plot():
    os.environ.setdefault('MPLCONFIGDIR', str(RESULTS / 'final_reviewed/.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    published, simulated = comparison_series()
    fig, ax = plt.subplots(figsize=(7, 4.2))
    handles = []
    for index, (policy, label) in enumerate(zip(POLICIES, LABELS)):
        color = f'C{index}'
        x, y = zip(*published[policy])
        ax.plot(x, y, linestyle='--', color=color)
        x, y, half = zip(*simulated[policy])
        ax.errorbar(x, y, yerr=half, marker='o', markersize=4, capsize=3,
                    color=color, linewidth=1.2)
        handles.append(Line2D([], [], color=color, label=label))
    handles.extend([
        Line2D([], [], color='black', linestyle='--', label='Manuscript reading'),
        Line2D([], [], color='black', marker='o', label='Simulation (95% seed intervals)'),
    ])
    ax.set(xlabel='Report interval T', ylabel='Mean response time', xticks=[2, 5, 10, 15, 20, 25])
    ax.legend(handles=handles, fontsize=8, ncol=2, loc='upper left',
              bbox_to_anchor=(0, .93))
    ax.grid(alpha=.2)
    fig.tight_layout()
    output = ROOT / 'docs/figures/fig4_corrected.pdf'
    fig.savefig(output)
    plt.close(fig)
    print('Generated docs/figures/fig4_corrected.pdf (distinct-worker T=2,10,25)')


if __name__ == '__main__':
    plot()
