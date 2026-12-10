#!/usr/bin/env python3
"""Build only the prototype section/figure from audited hardware measurements."""
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT/'dispatchers/results'
T7 = 2.447


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def interval(values):
    return statistics.mean(values), T7*statistics.stdev(values)/math.sqrt(len(values))


def main():
    raw = rows(RESULTS/'raw_runs.csv')
    summary = rows(RESULTS/'summary.csv')
    manifest = json.loads((RESULTS/'manifest.json').read_text())
    assert 'finished' in manifest
    assert len(raw)==329 and len(summary)==47
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/'dispatchers'/name).read_bytes()).hexdigest()==digest, name
    groups = {}
    for row in raw:
        groups.setdefault((row['experiment'], row['label']), []).append(row)
        assert int(row['measured_rpcs'])==(300000 if row['experiment']=='high_rate_500krps' else 200000)
        assert float(row['dispatcher_thread_cpu_ns_per_rpc'])>0
        assert float(row['drain_elapsed_sec'])>=float(row['dispatch_elapsed_sec'])
        assert float(row['completed_krps'])<=float(row['dispatch_rate_krps'])+.001
        # Printed durations have four decimals; independently check the rate
        # identity to the error allowed by that rounding.
        inferred=int(row['measured_rpcs'])/(1000*float(row['completed_krps']))
        assert abs(inferred-float(row['drain_elapsed_sec']))<.000051
        total=sum(int(row[k]) for k in ('status_msgs','probe_msgs','idle_msgs'))
        assert abs(total/int(row['measured_rpcs'])-float(row['protocol_msgs_per_rpc']))<.000051
    cells = {}
    for cell in summary:
        key = cell['experiment'], cell['label']
        group = groups[key]
        assert len(group)==7 and {int(r['seed']) for r in group}==set(range(1,8))
        for metric in ('mean_us','p99_us','protocol_msgs_per_rpc',
                       'dispatch_path_ns_per_rpc','dispatcher_thread_cpu_ns_per_rpc'):
            mean, half = interval([float(r[metric]) for r in group])
            assert abs(mean-float(cell[metric]))<1e-7
            if metric in ('mean_us','p99_us'):
                assert abs(half-float(cell[metric+'_ci']))<1e-6
                assert abs(statistics.median(float(r[metric]) for r in group)-float(cell[metric+'_med']))<1e-7
        cells[key] = cell

    paired=[]
    for exp in ('heavy_alpha','heavy_exp','bimodal_darc'):
        a={r['seed']:r for r in groups[exp,'work_overrun']}
        for baseline in ('work_error_completion','work_completion_ack','work_periodic'):
            b={r['seed']:r for r in groups[exp,baseline]}
            contrast=dict(experiment=exp,policy='work_overrun',baseline=baseline,seeds=7)
            for metric in ('mean_us','p99_us','protocol_msgs_per_rpc'):
                mean,half=interval([float(a[s][metric])-float(b[s][metric]) for s in a])
                contrast[metric+'_difference']=mean
                contrast[metric+'_difference_ci']=half
            paired.append(contrast)
    with (RESULTS/'paired_comparisons.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,list(paired[0]),lineterminator='\n')
        writer.writeheader();writer.writerows(paired)

    def get(exp,policy):return cells[exp,policy]
    def val(cell,key):return float(cell[key])
    def tex_interval(cell,key):return f"${val(cell,key):.1f}\\pm{val(cell,key+'_ci'):.1f}$"
    def contrast(exp,baseline):return next(r for r in paired if r['experiment']==exp and r['baseline']==baseline)

    # Paper figure: keep the four work-based comparators together, rather than
    # mixing count-based and work-based routing in the trigger ablation.
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    policies=('work_completion_ack','work_error_completion','work_periodic','work_overrun')
    names=('Every\ncompletion','Error at\ncompletion','Periodic','Error during\nexecution')
    figure,axes=plt.subplots(1,3,figsize=(11.5,3.7))
    for ax,(exp,title) in zip(axes,(('heavy_alpha','Lognormal: bounded noise'),
                                  ('heavy_exp','Lognormal: exponential noise'),
                                  ('bimodal_darc','Bimodal: class predictions'))):
        data=[get(exp,p) for p in policies]
        means=[val(r,'p99_us') for r in data]
        half=[val(r,'p99_us_ci') for r in data]
        x=np.arange(len(data))
        ax.bar(x,means,yerr=half,capsize=3,color=['0.55','#cc79a7','#0072b2','#d55e00'])
        ax.scatter(x,[val(r,'p99_us_med') for r in data],color='black',marker='D',s=20,
                   label='Median across seeds',zorder=4)
        top=max(m+h for m,h in zip(means,half))
        for j,r in enumerate(data):
            ax.text(j,means[j]+half[j]+top*.035,f"m={val(r,'protocol_msgs_per_rpc'):.3f}",ha='center',fontsize=7)
        ax.set(xticks=x,xticklabels=names,ylabel='p99 response time (microseconds)',title=title,ylim=(0,top*1.23))
        ax.tick_params(axis='x',labelsize=8)
        ax.tick_params(axis='y',labelsize=8)
        ax.grid(axis='y',alpha=.2)
    axes[0].legend(fontsize=7)
    figure.tight_layout()
    figure.savefig(ROOT/'docs/figures/prototype_overrun.pdf',bbox_inches='tight')
    figure.savefig(RESULTS/'prototype_overrun.png',dpi=180,bbox_inches='tight')
    plt.close(figure)

    noisy=get('heavy_exp','work_overrun')
    only=get('heavy_exp','work_error_completion')
    ack=get('heavy_exp','work_completion_ack')
    periodic=get('heavy_exp','work_periodic')
    c=contrast('heavy_exp','work_error_completion')
    ca=contrast('heavy_exp','work_completion_ack')
    cp=contrast('heavy_exp','work_periodic')
    reduction=100*(1-val(noisy,'p99_us')/val(only,'p99_us'))
    ack_reduction=100*(1-val(noisy,'p99_us')/val(ack,'p99_us'))
    ack_saving=100*(1-val(noisy,'protocol_msgs_per_rpc')/val(ack,'protocol_msgs_per_rpc'))
    async_cell=get('exp_frontier','periodic_async_T10')
    age=get('exp_frontier','periodic_age_T10')
    msr=get('exp_frontier','msr_et_K3')
    fresh=get('exp_frontier','fresh2')
    high=get('high_rate_500krps','msr_et_K3')
    section=[r'\section{Prototype: sparse feedback across CPU cores}\label{sec:prototype}',
        r'\paragraph{Setting and protocol.} We test the feedback mechanisms in a C++20 prototype with one dispatcher thread and six FIFO worker threads, pinned to seven distinct physical cores of an AMD Ryzen 7 4800H. Requests execute synthetic busy-spin service rather than application code or network I/O. Workers record completions locally, modeling replies that bypass the dispatcher. Learning a worker\textquotesingle s state therefore requires a separate status update.',
        r'Requests travel through single-producer, single-consumer queues. A triple-buffered mailbox publishes each worker\textquotesingle s queue count, head-job age, and last observed assignment sequence. Sequence numbers let the dispatcher incorporate assignments still in transit when a report arrives. Fresh probes read queue count and sequence number as one consistent snapshot. Concurrency tests pass under ThreadSanitizer; this checks the tested executions, rather than proving every protocol state correct.',
        r'\paragraph{Checking during execution.} The held-out trigger in Section~\ref{sec:trigger} can report only at completions. The prototype tests a direct extension: workers also compare mirrored predicted work against a reconstruction from their current FIFO queue during request execution. Reconstruction uses predicted sizes and elapsed service, not the true remaining work; an overdue head retains one mean service time. Checks occur every quarter of a mean service time, with a cooldown of 1.5 mean service times between in-progress alerts. The error threshold is one mean service time. Periodic rebuilding uses $T=2$ mean service times ($50\,\mu$s). All work-based comparators use the same reconstruction rule. Completion-only error checks provide the direct ablation; reporting at every completion and periodic rebuilding provide additional baselines.',
        r'\paragraph{Evaluation.} The evaluation covers 47 configurations with seven paired workload seeds each (329 runs), with condition order shuffled. The main setting uses $N=6$, $\lambda=0.85$, and mean service $25\,\mu$s: 20\,000 warm-up requests precede 200\,000 measured requests, approximately one second per run. A $10\,\mu$s stress setting uses 300\,000 measured requests. Every measured request is followed to completion. Values below average the per-run mean or p99; margins are approximate 95\% Student-$t$ half-widths across seven seeds. Paired differences are computed within seeds first and are exploratory, without a multiple-comparison adjustment.',
        r'\begin{table}[htbp]\centering\small',
        r'\caption{Prototype with lognormal service ($C^2=16$) and exponential prediction noise. All four policies route by predicted work; latency units are $\mu$s. Messages are logical protocol operations per request.}\label{tab:prototype}',
        r'\begin{tabular}{lrrr}\toprule',
        r'Work-update rule & Messages/request & Mean & p99\\\midrule']
    for policy,name in zip(policies,('Every completion','Error at completion','Periodic ($T=2$)','Error during execution')):
        row=get('heavy_exp',policy)
        section.append(f"{name} & {val(row,'protocol_msgs_per_rpc'):.3f} & {tex_interval(row,'mean_us')} & {tex_interval(row,'p99_us')}"+r'\\')
    section.extend([r'\bottomrule\end{tabular}\end{table}',
        f"Enabling in-progress checks changes p99 by ${c['p99_us_difference']:.1f}\\pm{c['p99_us_difference_ci']:.1f}\\,\\mu$s relative to completion-only error checks, a {reduction:.0f}\\% reduction in the measured averages. It also uses more reports ({val(only,'protocol_msgs_per_rpc'):.3f} versus {val(noisy,'protocol_msgs_per_rpc'):.3f} per request), so this comparison does not hold message cost fixed. Compared with reporting every completion, it gives {ack_reduction:.0f}\\% lower p99 with {ack_saving:.0f}\\% fewer logical messages. Against periodic reconstruction, the paired p99 difference is ${cp['p99_us_difference']:.1f}\\pm{cp['p99_us_difference_ci']:.1f}\\,\\mu$s; this interval must be considered alongside the lower message rate. Figure~\\ref{{fig:prototype}} shows the other prediction regimes.",
        r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{prototype_overrun.pdf}\caption{Prototype work-policy comparisons. Bars show averages of seven per-run p99 values with approximate 95\% intervals; diamonds show their medians. Labels give logical messages per request. Lognormal sizes have $C^2=16$; bimodal sizes use a 95/5 short/long mix. Differences between paired runs have separate intervals reported in the text and saved data.}\label{fig:prototype}\end{figure}',
        f"For exponential service with mean report interval $T=10$ service-time units, age correction lowers mean response from {val(async_cell,'mean_us'):.1f} to {val(age,'mean_us'):.1f}\\,$\\mu$s at approximately {val(age,'protocol_msgs_per_rpc'):.3f} messages per request. MSR error reports ($K=3$) give p99 {val(msr,'p99_us'):.1f}\\,$\\mu$s versus {val(fresh,'p99_us'):.1f}\\,$\\mu$s for fresh two-choice, at {val(msr,'protocol_msgs_per_rpc'):.3f} versus {val(fresh,'protocol_msgs_per_rpc'):.3f} logical messages. These are measured tradeoffs, not an equivalence guarantee. The stress run completes approximately {val(high,'completed_krps'):.0f} thousand requests per second including final queue drain; this is an evaluated input rate, not maximum system capacity.",
        r'\paragraph{Scope.} These results evaluate feedback timing on a single, non-isolated CPU host. They do not implement NIC processing, kernel bypass, Shinjuku\textquotesingle s preemption, or the reserved-core scheduler of Perséphone. The hardware setting differs from the simulator\textquotesingle s worker counts, load, and trigger calibration, so it tests an analogous completion-only limitation rather than proving the cause of the earlier negative result. Service requirements are clipped to $[0.2\,\mu\mathrm{s},50\,\mathrm{ms}]$. Longer duration and cross-host checks remain future work. Logical report counts are not cache-coherence event counts. Dispatch-path timing excludes between-arrival polling; a separate thread-CPU metric includes polling and busy-waiting throughout the dispatch window. Full results retain medians, context-switch counts, and early/late latency diagnostics in addition to the averages.'])
    (ROOT/'docs/prototype_results.tex').write_text('% Generated by scripts/build_prototype_results.py.\n'+'\n\n'.join(section)+'\n')

    report=['# Corrected multicore prototype benchmark','',
            '329 runs; seven paired seeds per configuration. Fresh probes now read a consistent '
            'queue/sequence pair. Dispatch-path wall time and full dispatcher thread CPU time '
            'are separate metrics. Conditions were shuffled with seed 20261210. Previous '
            'results remain in history/pre-probe-fix and are excluded from these summaries.','',
            'Protocol messages are logical status/probe operations, not measured physical '
            'coherence traffic. Full thread CPU includes polling and busy-waiting; dispatch-path '
            'time excludes work between arrivals. Throughput includes worker queue drain.','',
            '| Setting | Policy | Messages/request | Mean ± CI (µs) | Median mean | p99 ± CI (µs) | Median p99 | Path ns/request | Thread CPU ns/request |',
            '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in summary:
        report.append(f"| {r['experiment']} | {r['label']} | {val(r,'protocol_msgs_per_rpc'):.3f} | "
                      f"{val(r,'mean_us'):.1f} ± {val(r,'mean_us_ci'):.1f} | {val(r,'mean_us_med'):.1f} | "
                      f"{val(r,'p99_us'):.1f} ± {val(r,'p99_us_ci'):.1f} | {val(r,'p99_us_med'):.1f} | "
                      f"{val(r,'dispatch_path_ns_per_rpc'):.1f} | {val(r,'dispatcher_thread_cpu_ns_per_rpc'):.1f} |")
    report.extend(['','## Paired work-overrun comparisons','',
                   'Negative differences favor work-overrun. Margins are 95% Student-t '
                   'half-widths across seven within-seed differences, unadjusted for multiple comparisons.','',
                   '| Setting | Baseline | Mean difference (µs) | p99 difference (µs) | Message difference/request |',
                   '|---|---|---:|---:|---:|'])
    for r in paired:
        report.append(f"| {r['experiment']} | {r['baseline']} | "
                      f"{r['mean_us_difference']:.2f} ± {r['mean_us_difference_ci']:.2f} | "
                      f"{r['p99_us_difference']:.2f} ± {r['p99_us_difference_ci']:.2f} | "
                      f"{r['protocol_msgs_per_rpc_difference']:.3f} ± {r['protocol_msgs_per_rpc_difference_ci']:.3f} |")
    report.extend(['','The work-error trigger with in-progress checks generally sends more '
                   'reports than the completion-only error trigger at the same threshold. '
                   'Its advantage is not a matched-budget timing comparison. Reporting every '
                   'completion and periodic rebuilding are additional operating points.','',
                   'The optional prediction-quality gate is an auxiliary heuristic, not an '
                   'implementation of Perséphone DARC. Switching modes does not by itself '
                   'establish a performance improvement; compare its row against fixed work '
                   'and MSR policies, including the exponential-noise regime.','',
                   'Runs are short, single-host busy-spin experiments on non-isolated Linux. '
                   'Early/late ratios and involuntary context switches are retained as diagnostics, '
                   'not used to discard unfavorable runs. This is not a production RPC/network '
                   'benchmark or a proof of stationary tail latency.',''])
    (RESULTS/'REPORT.md').write_text('\n'.join(report))
    audit=dict(runs=len(raw),configurations=len(summary),seeds=7,
               source_hashes_verified=True,summary_values_verified=True,
               cpu_metrics_separated=True,paired_comparisons=len(paired))
    (RESULTS/'audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print('Audited 329 runs; generated prototype section, paper figure, paired comparisons, and full report.')


if __name__=='__main__':main()
