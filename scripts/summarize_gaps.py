#!/usr/bin/env python3
"""Generate report tables/figures from the completed proposal-gap studies."""
import csv
import json
import math
import os
import statistics
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "results/full"
OUT = FULL / "proposal_gaps"


def load(folder, filename="summary.csv"):
    return list(csv.DictReader((FULL / folder / filename).open()))


def find(rows, **fields):
    matched = [r for r in rows if all(
        (float(r[k]) == v if isinstance(v, (int, float)) else r[k] == v)
        for k, v in fields.items())]
    if len(matched) != 1: raise ValueError((fields, len(matched)))
    return matched[0]


def main():
    OUT.mkdir(exist_ok=True)
    heavy = load("heavy_full_grid")
    lsq = load("lsq_faithful")
    ties = load("ties_large")
    follow = load("growth_followup", "comparisons.csv")
    tie_seeds = load("ties_large", "seed_results.csv")
    # Seed-level excursions: do not pool seeds as independent jobs.
    flagged_keys = {tuple(r[k] for k in ("policy", "dist", "prediction", "n", "lambda", "scv", "interval", "sample_d", "sample_prob", "pull_rate", "error_threshold", "completions"))
                    for r in heavy if r["queue_growth_flag"] == "1"}
    seed_diagnostics = []
    for folder in ("heavy_full_grid", "growth_followup"):
        for r in load(folder, "seed_results.csv"):
            identity = tuple(r[k] for k in ("policy", "dist", "prediction", "n", "lambda", "scv", "interval", "sample_d", "sample_prob", "pull_rate", "error_threshold", "completions"))
            if identity not in flagged_keys: continue
            early, late = float(r["early_queue"]), float(r["late_queue"])
            seed_diagnostics.append({**{k: r[k] for k in ("policy", "dist", "prediction", "n", "lambda", "scv", "interval", "sample_d", "sample_prob", "pull_rate", "error_threshold", "completions", "seed", "horizon", "warm", "service_mean", "service_max")},
                "early_queue": early, "late_queue": late, "queue_change": late-early,
                "seed_growth_flag": int(late > 1.2*early+.2),
                "nominal_load_times_service_mean": float(r["lambda"])*float(r["service_mean"])})
    with (OUT / "growth_seed_diagnostics.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, seed_diagnostics[0]); w.writeheader(); w.writerows(seed_diagnostics)
    coverage, comparisons = [], []
    for n in (32, 100):
        for lam in (.7, .9, .95):
            group = [r for r in heavy if float(r["n"]) == n and float(r["lambda"]) == lam]
            item = dict(n=n, load=lam, policy_cells=len(group),
                        growth_cells=sum(int(r["queue_growth_flag"]) for r in group))
            for pred in ("alpha", "exp"):
                wins = valid = 0
                for dist in ("lognormal", "bounded_pareto"):
                    for scv in (1, 4, 16, 64):
                        common = dict(n=n, **{"lambda": lam}, dist=dist, scv=scv, prediction=pred, interval=2)
                        work = find(group, policy="ll_total", **common)
                        count = find(group, policy="record_insert", **common)
                        good = work["queue_growth_flag"] == count["queue_growth_flag"] == "0"
                        assert work["messages_per_job"] == count["messages_per_job"]
                        ratio = float(work["mean"]) / float(count["mean"])
                        comparisons.append({**common, "ratio": ratio, "usable": int(good)})
                        valid += good; wins += good and ratio < 1
                item[pred + "_work_lower"] = wins; item[pred + "_valid_pairs"] = valid
            coverage.append(item)
    for name, rows in (("heavy_coverage.csv", coverage), ("heavy_work_count.csv", comparisons)):
        with (OUT / name).open("w", newline="") as f:
            w = csv.DictWriter(f, rows[0]); w.writeheader(); w.writerows(rows)
    heavy_seed_groups = {}
    for r in load("heavy_full_grid", "seed_results.csv"):
        if r["prediction"] != "exact" or r["policy"] not in ("fresh2", "lsq_sample_d"): continue
        if r["policy"] == "lsq_sample_d" and r["sample_d"] != "2": continue
        identity = tuple(r[k] for k in ("n", "lambda", "dist", "scv", "policy"))
        heavy_seed_groups.setdefault(identity, {})[int(r["seed"])] = r
    lsq_heavy = []
    for r in heavy:
        if r["prediction"] != "exact" or r["policy"] != "lsq_sample_d" or r["sample_d"] != "2": continue
        identity = tuple(r[k] for k in ("n", "lambda", "dist", "scv"))
        fresh = find(heavy, policy="fresh2", prediction="exact", n=int(r["n"]),
                     **{"lambda": float(r["lambda"])}, dist=r["dist"], scv=float(r["scv"]))
        item = {k: r[k] for k in ("n", "lambda", "dist", "scv")}
        item["usable"] = int(r["queue_growth_flag"] == fresh["queue_growth_flag"] == "0")
        assert float(r["messages_per_job"]) == float(fresh["messages_per_job"]) == 4
        d_seeds, f_seeds = heavy_seed_groups[(*identity, "lsq_sample_d")], heavy_seed_groups[(*identity, "fresh2")]
        for metric in ("mean", "p99"):
            deltas = [float(d_seeds[seed][metric]) - float(f_seeds[seed][metric]) for seed in range(1, 11)]
            item[metric + "_lsq_d2"] = r[metric]
            item[metric + "_fresh2"] = fresh[metric]
            item[metric + "_paired_difference"] = statistics.mean(deltas)
            item[metric + "_paired_half_width"] = 2.262*statistics.stdev(deltas)/math.sqrt(10)
        lsq_heavy.append(item)
    with (OUT / "lsq_heavy_comparison.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, lsq_heavy[0]); w.writeheader(); w.writerows(lsq_heavy)
    paired = []
    for n in (32, 100):
        for lam in (.7, .9, .95):
            rr = {int(r["seed"]): r for r in tie_seeds if int(r["n"]) == n and float(r["lambda"]) == lam and r["policy"] == "round_robin"}
            for interval in (10, 20, 50, 100, 200, 500, 1000):
                fixed = {int(r["seed"]): r for r in tie_seeds if int(r["n"]) == n and float(r["lambda"]) == lam and r["policy"] == "record_insert" and r["ties"] == "fixed" and float(r["interval"]) == interval}
                item = dict(n=n, load=lam, interval=interval)
                for metric in ("mean", "p99"):
                    differences = [float(fixed[s][metric]) - float(rr[s][metric]) for s in range(1, 11)]
                    item[metric + "_fixed_minus_rr"] = statistics.mean(differences)
                    item[metric + "_paired_half_width"] = 2.262 * statistics.stdev(differences) / math.sqrt(10)
                paired.append(item)
    with (OUT / "ties_paired.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, paired[0]); w.writeheader(); w.writerows(paired)
    final = [r for r in follow if int(r["multiplier"]) == 4]
    policy_diagnostics = []
    for policy in sorted({r["policy"] for r in final}):
        cells = [r for r in final if r["policy"] == policy]
        policy_diagnostics.append(dict(policy=policy, baseline_flagged_cells=len(cells),
            flag_at_40000=sum(int(r["queue_growth_flag"]) for r in cells),
            unresolved_at_40000=sum(r["status"] == "growth_unresolved" for r in cells),
            latency_interval_nonoverlap=sum(r["interval_overlap"] == "0" for r in cells)))
    with (OUT / "growth_by_policy.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, policy_diagnostics[0]); w.writeheader(); w.writerows(policy_diagnostics)
    # An illustrative random-routing case: select the flagged baseline case
    # with the largest aggregate late queue, not a hand-picked seed.
    example = max((r for r in heavy if r["policy"] == "random" and r["prediction"] == "exact" and r["queue_growth_flag"] == "1"), key=lambda r: float(r["late_queue"]))
    example_keys = ("policy", "dist", "prediction", "n", "lambda", "scv")
    example_rows = [r for r in seed_diagnostics if all(r[k] == example[k] for k in example_keys)]
    trajectories = []
    for horizon in (10000, 20000, 40000):
        points = [r for r in example_rows if float(r["horizon"]) == horizon]
        assert len(points) == 10
        trajectories.append(dict(horizon=horizon,
            early_queue=statistics.mean(r["early_queue"] for r in points),
            late_queue=statistics.mean(r["late_queue"] for r in points),
            largest_job=max(float(r["service_max"]) for r in points),
            size_mean_min=min(float(r["service_mean"]) for r in points),
            size_mean_max=max(float(r["service_mean"]) for r in points)))
    with (OUT / "growth_example.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, trajectories[0]); w.writeheader(); w.writerows(trajectories)
    info = dict(heavy_policy_cells=len(heavy), heavy_seed_rows=len(heavy)*10,
                heavy_growth_cells=sum(int(r["queue_growth_flag"]) for r in heavy),
                followup_final_status=dict(Counter(r["status"] for r in final)),
                followup_growth_at_4x=sum(int(r["queue_growth_flag"]) for r in final),
                followup_latency_nonoverlap_at_4x=sum(r["interval_overlap"] == "0" for r in final),
                heavy_growth_by_scv=dict(Counter(r["scv"] for r in heavy if r["queue_growth_flag"] == "1")))
    valid_lsq = [r for r in lsq_heavy if r["usable"]]
    info["heavy_lsq_d2_vs_fresh2"] = {"valid_cases": len(valid_lsq), **{
        metric + "_lower": sum(r[metric + "_paired_difference"] < 0 for r in valid_lsq)
        for metric in ("mean", "p99")}}
    (OUT / "analysis.json").write_text(json.dumps(info, indent=2) + "\n")
    tex = [r"\section{Completing the proposal comparisons}",
           r"The following runs complete the six-setting heavy-tailed grid, faithful sampling comparison, and long-interval tie experiment. Protocol details and source links are in \texttt{docs/protocol\_fidelity.md}. These are comparisons of existing ideas, not novelty claims.",
           r"\textbf{Faithful LSQ-Sample($d$).} Algorithm 1 of \cit{ref:lsq} samples $d$ distinct workers after routing and incrementing the local estimate. I implement that order for one continuous-time arrival at a time, without age correction. Every arrival sends $d$ requests and receives $d$ replies, exactly $2d$ messages. The legacy \texttt{lsq\_sample} instead probes one worker before routing with probability $p$; figures label it \texttt{lsq\_prob\_one}. Its low-budget herding results above do not describe unthrottled LSQ-Sample($d$). The faithful policy is \texttt{lsq\_sample\_d}. The paper's slotted heterogeneous multi-dispatcher model is not reproduced here.",
           r"\begin{center}\small\begin{tabular}{lrrr}\toprule Rule & Messages/job & Mean & p99\\\midrule"]
    for d in (1, 2, 4):
        r = find(lsq, policy="lsq_sample_d", n=100, **{"lambda": .9}, sample_d=d)
        tex.append(f"LSQ-Sample({d}) & {float(r['messages_per_job']):.3f} & ${float(r['mean']):.3f}\\pm{2.262*float(r['mean_se']):.3f}$ & ${float(r['p99']):.2f}\\pm{2.262*float(r['p99_se']):.2f}$" + r"\\")
        periodic = min(
            (x for x in lsq if x['policy']=='record_insert' and int(x['n'])==100 and float(x['lambda'])==.9),
            key=lambda x: abs(float(x['messages_per_job'])-2*d))
        tex.append(f"Periodic record insert, matched $2d={2*d}$ & {float(periodic['messages_per_job']):.3f} & ${float(periodic['mean']):.3f}\\pm{2.262*float(periodic['mean_se']):.3f}$ & ${float(periodic['p99']):.2f}\\pm{2.262*float(periodic['p99_se']):.2f}$" + r"\\")
    tex += [r"\bottomrule\end{tabular}\end{center}",
            r"The table uses $N=100,\lambda=0.9$; the saved LSQ suite covers all six settings with ten seeds. Integer $d\ge1$ has no operating point below two messages/job under this accounting. At the same nominal costs, synchronized record insert has lower mean in this slice. Fresh two-choice at four messages/job has mean " + f"{float(find(lsq, policy='fresh2', n=100, **{'lambda':.9})['mean']):.3f}" + r". The comparison concerns latency and measured messages in this model, not the LSQ paper's stability guarantees.",
            r"\textbf{Pull fidelity.} In Section 3.2.1 of \cit{ref:gtz}, every idle worker sends Poisson reminders even if its token is already stored; duplicate and overflow messages still travel. Our historical \texttt{pull} suppresses reminders while a token is stored and permits $N$ tokens. It is a suppressed idle-token variant. Suppression changes message cost even when duplicates would leave the token set unchanged. All pull costs and frontier statements in this report refer only to that variant; they are not a replication or evaluation of the cited policy's communication tradeoff.",
            r"\textbf{Full heavy-tailed grid.} I ran \texttt{run\_full.py --mode heavy --full-grid}: 144 workload settings, 41 policies per setting, ten paired seeds, " + f"{len(heavy):,}".replace(',',r'\,') + r" policy cells and 59\,040 per-seed rows. Total horizon is 10\,000 with the first 2\,000 discarded. The 39 original policies are retained and faithful LSQ-Sample(1) and (2) are added. Count-only simulations are reused across prediction labels because they never read predictions; seeds remain independent. The separate MSR heavy suite remains limited to $N=32,\lambda=0.9$.",
            r"\begin{center}\small\begin{tabular}{rrrrr}\toprule $N$ & $\lambda$ & Growth cells / 984 & $\alpha$: work lower / valid & Exp.: work lower / valid\\\midrule"]
    for r in coverage:
        tex.append(f"{r['n']} & {r['load']} & {r['growth_cells']} & {r['alpha_work_lower']}/{r['alpha_valid_pairs']} & {r['exp_work_lower']}/{r['exp_valid_pairs']}" + r"\\")
    tex += [r"\bottomrule\end{tabular}\end{center}",
            r"The last columns compare mean response for periodic Least-Loaded-Total with count record insert at the same $T=2$ and exactly the same measured cost, over two distributions and four SCVs. Pairs with either growth flag are excluded. These are counts of lower point estimates, not tests of statistical significance. Figure~\ref{fig:heavygrid} shows the ratios. The prediction-quality finding therefore has a broader test than the original $N=32,\lambda=0.9$ slice, with the exclusions shown explicitly.",
            r"\begin{figure}[t]\centering\includegraphics[width=\linewidth]{heavy_full_grid_ratios.pdf}\caption{Mean response ratio, periodic predicted work / count record insert, both $T=2$. A ratio below one favors predicted work. Growth-flagged pairs are omitted; absence of a flag does not establish stationarity.}\label{fig:heavygrid}\end{figure}",
            r"\textbf{Investigating growth.} " + str(info['heavy_growth_cells']) + r" full-grid cells carry the early/late queue flag. I reran every flagged cell at total horizons 20\,000 and 40\,000, with warm-ups 4\,000 and 8\,000. Each has ten paired seeds at every duration. Comparing 20\,000 with 40\,000, " + str(info['followup_final_status'].get('last_two_durations_pass',0)) + r" cells have no flag at either duration and both latency changes within the sums of their 95\% half-widths. The remaining " + str(info['followup_final_status'].get('growth_unresolved',0)) + r" remain growth/unresolved; " + str(info['followup_growth_at_4x']) + r" still carry the heuristic flag at 40\,000. Their latency values are saved only as transient diagnostics, not stationary performance estimates. The original flagged points stay excluded from the baseline latency plots and frontiers. Other baseline cells have not all received a duration check.",
            r"A growth flag is not proof of instability. Random routing with these finite-second-moment sizes is stable for $\lambda<1$; its M/G/1 reference is $1+\lambda(1+C^2)/(2(1-\lambda))$. For $C^2=64,\lambda=0.95$ this is 618.5, illustrating the long queue scale. Per-seed service means, maxima, load-times-service-mean diagnostics and queue changes are retained to distinguish heavy-tail excursions from a persistent trend. Raw growth and interval-overlap outcomes are in \texttt{growth\_followup/comparisons.csv}.",
            r"\textbf{Fixed-order ties at larger $T$.} For all six exponential settings, I compared fixed and random ties at $T=10,20,50,100,200,500,1000$ against round robin, using 50\,000 total time units and a 10\,000 warm-up. Table entries below are mean responses; Figure~\ref{fig:tieslarge} gives the detailed $N=100,\lambda=0.9$ sweep.",
            r"\begin{center}\small\begin{tabular}{rrrrrr}\toprule $N$ & $\lambda$ & Fixed $T=10$ & Fixed $T=1000$ & Random $T=1000$ & Round robin\\\midrule"]
    for n in (32,100):
        for lam in (.7,.9,.95):
            common=dict(n=n,**{'lambda':lam})
            row=[str(n),str(lam)]
            for fields in (dict(policy='record_insert',ties='fixed',interval=10),dict(policy='record_insert',ties='fixed',interval=1000),dict(policy='record_insert',ties='random',interval=1000),dict(policy='round_robin')):
                r=find(ties,**common,**fields)
                row.append('growth' if r['queue_growth_flag']=='1' else f"{float(r['mean']):.3f}")
            tex.append(' & '.join(row)+r'\\')
    tex += [r"\bottomrule\end{tabular}\end{center}",
            r"A deterministic test confirms that fixed-order record insert is exactly round robin from an empty board with no subsequent reports. Finite $T$ periodically resets unequal counts, so convergence toward round robin need not be exact or monotone in this sweep. Paired mean and p99 differences from round robin, with 95\% intervals, are in \texttt{proposal\_gaps/ties\_paired.csv}.",
            r"\begin{figure}[t]\centering\includegraphics[width=\linewidth]{ties_large.pdf}\caption{Fixed versus random record-insert ties through $T=1000$, $N=100,\lambda=0.9$. Error bars are approximate 95\% intervals over ten seeds; dotted lines show round robin.}\label{fig:tieslarge}\end{figure}"]
    heavy_lsq_text = (r"\textbf{Faithful sampling under heavy tails.} At exactly four messages/job, LSQ-Sample(2) has a lower mean point estimate in "
        + str(info["heavy_lsq_d2_vs_fresh2"]["mean_lower"]) + " of " + str(len(valid_lsq))
        + " usable heavy-tailed cases than fresh two-choice, and a lower p99 in "
        + str(info["heavy_lsq_d2_vs_fresh2"]["p99_lower"]) + ". These are the 48 distinct distribution/SCV/worker-count/load cases; count-only policies do not gain extra observations from prediction labels. Both policies send two requests and two replies per job, but LSQ retains an estimate for every worker and routes over the whole board. Per-case paired differences and 95\\% half-widths are in "
        + r"\texttt{proposal\_gaps/lsq\_heavy\_comparison.csv}. Lower point estimates alone are not claims of significance or general superiority.")
    tex.insert(next(i for i, text in enumerate(tex) if text.startswith(r"\textbf{Pull fidelity")), heavy_lsq_text)
    example_text = (r"\textbf{A random-routing growth diagnostic.} Among baseline-flagged random-routing cases, the largest aggregate late queue occurs at "
        + f"$N={example['n']},\\lambda={example['lambda']}$, {example['dist'].replace('_', ' ')} $C^2={float(example['scv']):g}$. "
        + "The first/last-quarter queue means per worker are "
        + "; ".join(f"{r['early_queue']:.1f}/{r['late_queue']:.1f} at $H={r['horizon']}$" for r in trajectories)
        + ". The largest generated job among its ten seeds grows from "
        + f"{trajectories[0]['largest_job']:.0f} at the baseline to {trajectories[-1]['largest_job']:.0f} at the longest horizon. "
        + "These queue diagnostics and the analytic stability of random routing caution against treating a short-run flag as evidence of overload. They also do not certify the observed tail latency as stationary. The complete seed and policy breakdowns are saved with the report tables.")
    tex.insert(next(i for i, text in enumerate(tex) if text.startswith(r"\textbf{Fixed-order")), example_text)
    (ROOT/'docs/gap_results.tex').write_text('\n\n'.join(tex)+'\n')
    os.environ.setdefault('MPLCONFIGDIR',str(OUT/'.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(10,6.5),sharex=True,sharey=True)
    for i,dist in enumerate(('lognormal','bounded_pareto')):
        for j,pred in enumerate(('alpha','exp')):
            ax=axes[i,j]
            for n in (32,100):
                for lam,color in zip((.7,.9,.95),('C0','C1','C2')):
                    points=sorted((r for r in comparisons if r['n']==n and r['lambda']==lam and r['dist']==dist and r['prediction']==pred and r['usable']),key=lambda r:r['scv'])
                    ax.plot([r['scv'] for r in points],[r['ratio'] for r in points],marker='o',linestyle='-' if n==32 else '--',color=color,label=f'N={n}, λ={lam}')
            ax.axhline(1,color='gray',linewidth=.8)
            ax.set(xscale='log',yscale='log',title=f'{dist}, {pred} predictions',xlabel='Service SCV',ylabel='Mean ratio: work / count')
            ax.set_xticks([1,4,16,64],['1','4','16','64']);ax.grid(alpha=.2)
    axes[0,1].legend(fontsize=7,ncol=2)
    fig.tight_layout();fig.savefig(ROOT/'docs/figures/heavy_full_grid_ratios.pdf');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5))
    for ties_kind in ('fixed','random'):
        points=sorted((r for r in ties if r['n']=='100' and r['lambda']=='0.9' and r['policy']=='record_insert' and r['ties']==ties_kind and r['queue_growth_flag']=='0'),key=lambda r:float(r['interval']))
        for metric,ax in zip(('mean','p99'),axes):
            ax.errorbar([float(r['interval']) for r in points],[float(r[metric]) for r in points],yerr=[2.262*float(r[metric+'_se']) for r in points],marker='o',capsize=2,label=ties_kind)
            rr=find(ties,policy='round_robin',n=100,**{'lambda':.9})
            if ties_kind=='fixed':ax.axhline(float(rr[metric]),linestyle=':',color='gray',label='round robin')
            ax.set(xscale='log',xlabel='Report interval T',ylabel=metric+' response');ax.grid(alpha=.2)
    axes[1].legend();fig.tight_layout();fig.savefig(ROOT/'docs/figures/ties_large.pdf');plt.close(fig)
    print(json.dumps(info,indent=2))


if __name__ == '__main__': main()
