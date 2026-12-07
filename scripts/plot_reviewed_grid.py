#!/usr/bin/env python3
"""Plot every reviewed workload setting without unsettled latency estimates."""
import csv
import os
from collections import defaultdict
from pathlib import Path

from frontier import SETTING, WORK, LEGACY_POLICIES, label

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = ROOT / 'results/full/final_reviewed'
SOURCES = ('heavy_full_grid', 'heavy_sparse_all', 'exponential_all', 'sparse_all',
           'lsq_faithful', 'variants', 'ties_large', 'fig4_exact', 'pull_by_prediction')


def main():
    groups = defaultdict(dict)
    for source in SOURCES:
        for row in csv.DictReader((REVIEWED / source / 'summary.csv').open()):
            if row['policy'] in WORK and row['prediction'] == 'exact':
                continue
            key = tuple(row[k] for k in SETTING)
            rule = label(row)
            # Select the latest checked run before filtering its outcome.
            old = groups[key].get(rule)
            if old is None or float(row['horizon']) > float(old['horizon']):
                groups[key][rule] = row
    os.environ.setdefault('MPLCONFIGDIR', str(REVIEWED / '.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    def series_label(row):
        name = {'lsq_sample': 'lsq_prob_one', 'pull': 'pull_suppressed'}.get(row['policy'], row['policy'])
        if row['policy'] == 'lsq_sample_d':
            name += ' d=' + row['sample_d']
        if row['timing'] != 'sync':
            name += ' ' + row['timing']
        if row['age_correct'] == '1':
            name += ' age'
        if row['ties'] != 'random':
            name += ' ' + row['ties'] + ' ties'
        if row['overtime'] != 'floor':
            name += ' ' + row['overtime']
        return name

    output = REVIEWED / 'budget_atlas.pdf'
    index = []
    with PdfPages(output, metadata={'Title': 'Duration-reviewed message-budget comparisons'}) as pdf:
        for page, (key, by_rule) in enumerate(sorted(groups.items()), 1):
            legacy = sum(r['policy'] in LEGACY_POLICIES for r in by_rule.values())
            eligible = [r for r in by_rule.values() if r['policy'] not in LEGACY_POLICIES
                        and r['duration_status'] == 'duration_check_pass'
                        and r['queue_growth_flag'] == '0']
            series = defaultdict(list)
            for row in eligible:
                series[series_label(row)].append(row)
            fig, axes = plt.subplots(1, 2, figsize=(12, 5))
            for i, (name, rows) in enumerate(sorted(series.items())):
                rows.sort(key=lambda r: float(r['messages_per_job']))
                color = plt.get_cmap('tab20')(i % 20)
                for ax, metric in zip(axes, ('mean', 'p99')):
                    positive = [r for r in rows if float(r['messages_per_job']) > 0]
                    if positive:
                        ax.errorbar([float(r['messages_per_job']) for r in positive],
                                    [float(r[metric]) for r in positive],
                                    yerr=[2.262 * float(r[metric + '_se']) for r in positive],
                                    color=color, marker='os^vD<>pPX*h'[i % 12],
                                    markersize=3, linewidth=.8, capsize=2, label=name)
                    for row in (r for r in rows if float(r['messages_per_job']) == 0):
                        ax.axhline(float(row[metric]), color=color, linestyle=':',
                                   linewidth=.8, label=name + ' (0 messages)')
            for ax, metric in zip(axes, ('mean', 'p99')):
                ax.set(xscale='log', yscale='log', xlabel='Measured messages per job',
                       ylabel=metric + ' response time')
                ax.grid(alpha=.2, which='both')
                if not eligible:
                    ax.text(.5, .5, 'No rule passes the duration check',
                            ha='center', transform=ax.transAxes)
            if series:
                axes[1].legend(fontsize=5.5, bbox_to_anchor=(1.02, 1), loc='upper left')
            n, load, dist, scv, prediction = key
            omitted = len(by_rule) - len(eligible)
            index.append(dict(page=page, **dict(zip(SETTING, key)),
                              eligible_rules=len(eligible), omitted_rules=omitted,
                              excluded_legacy_rules=legacy,
                              min_horizon=min((float(r['horizon']) for r in eligible), default=''),
                              max_horizon=max((float(r['horizon']) for r in eligible), default='')))
            fig.suptitle(f'N={n}, load={load}, {dist}, SCV={scv}, {prediction} predictions\n'
                         f'{legacy} legacy and {omitted - legacy} growing/inconclusive rules omitted; exact-size work oracles excluded')
            fig.text(.03, .015, 'Error bars: 95% seed half-widths. Latest checked durations vary by rule; see summary CSVs.', fontsize=7)
            fig.tight_layout(rect=(0, .04, 1, .94))
            pdf.savefig(fig)
            plt.close(fig)
    with (REVIEWED / 'budget_atlas_index.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, index[0])
        writer.writeheader()
        writer.writerows(index)
    print(f'Saved {len(groups)} reviewed workload pages to {output}')


if __name__ == '__main__':
    main()
