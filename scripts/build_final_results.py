#!/usr/bin/env python3
"""Generate the report's current tables and figures from duration-reviewed data."""
import csv,json,math,os,statistics,textwrap
from collections import Counter,defaultdict
from pathlib import Path
from final_convergence import typed,IDENTITY
from frontier import label,frontier,WORK
ROOT=Path(__file__).resolve().parents[1];F=ROOT/'results/full';R=F/'final_reviewed'

def load(folder,filename='summary.csv'):return list(csv.DictReader((folder/filename).open()))
def current(name):return [typed(r) for r in load(R/name)]
def find(rows,**fields):
    matches=[r for r in rows if all(math.isclose(float(r[k]),v,rel_tol=1e-9,abs_tol=1e-10) if isinstance(v,(float,int)) else r[k]==v for k,v in fields.items())]
    if len(matches)!=1:raise ValueError((fields,len(matches)))
    return matches[0]
def latency(r,metric='mean'):
    if r['duration_status']!='duration_check_pass':return r'\textit{'+('growth' if r['duration_status']=='growth' else 'unresolved')+'}'
    return f"${r[metric]:.2f}\\pm{2.262*r[metric+'_se']:.2f}$"
def table(headers,rows):
    headers=[r'\shortstack{'+r'\\'.join(textwrap.wrap(h,32,break_long_words=False,break_on_hyphens=False))+'}' if len(h)>32 else h for h in headers]
    return '\n'.join([r'\begin{center}\small\begin{tabular}{'+'l'+'r'*(len(headers)-1)+'}',r'\toprule', ' & '.join(headers)+r'\\\midrule',*[ ' & '.join(map(str,row))+r'\\' for row in rows],r'\bottomrule\end{tabular}\end{center}'])
def usable(r):return r['duration_status']=='duration_check_pass' and not r['queue_growth_flag']
def unique(rows):
    longest={}
    for r in rows:
        k=label({**r,'age_correct':str(r['age_correct'])})
        if k not in longest or r['horizon']>longest[k]['horizon']:longest[k]=r
    return list(longest.values())

def main():
    data={name:current(name) for name in ('heavy_full_grid','heavy_sparse_all','exponential_all','sparse_all','lsq_faithful','variants','ties_large','fig4_exact','pull_published')}
    tex=[r'\section{Duration audit}\label{sec:finalvalidation}']
    coverage=json.loads((R/'coverage.json').read_text());counts=Counter()
    rows=[]
    for name,c in coverage.items():
        counts.update(c);rows.append([r'\nolinkurl{'+name+'}',c.get('duration_check_pass',0),c.get('growth',0),c.get('unresolved_at_limit',0)])
    tex.append(r'Every saved single-dispatcher configuration in the table received a duration comparison. Ten seeds are retained at each checked duration. A comparison passes only if both adjacent runs are unflagged and changes in mean and p99 fit within the sums of their approximate 95\% half-widths. Repeated growth flags at adjacent durations are reported as growth. Other cases continue doubling up to a declared 16-fold cap or total horizon 320\,000, whichever is smaller; a cap is not a passing result. Cache reuse avoids recomputing identical simulator inputs, including count-only repetitions across prediction labels.')
    tex.append(table(['Study','Pass','Growth','Inconclusive'],rows))
    tex.append(f"Across {sum(counts.values()):,} configuration labels, {counts['duration_check_pass']:,} pass the empirical duration check, {counts['growth']:,} show repeated growth, and {counts['unresolved_at_limit']:,} remain inconclusive at the cap. These are configuration counts, including repeated count-only prediction labels, not independent algorithm discoveries. Current latency figures and frontiers exclude both growth and inconclusive cells. Passing a finite check is not proof of stationarity or stability.")
    tex.append(r'The growth flag compares arrival-sampled queue occupancy per worker in the last quarter of a measurement window with $1.2$ times its first-quarter mean plus $0.2$. It is a heuristic. Random routing with finite-second-moment service is stable for $\lambda<1$; its M/G/1 mean is $1+\lambda(1+C^2)/(2(1-\lambda))$, equal to 618.5 at $C^2=64,\lambda=0.95$. Long transients in this setting should not be described as proof of overload. Per-seed queue changes and service maxima are retained.')
    heavy=data['heavy_full_grid'];rows=[]
    for n in (32,100):
        for lam in (.7,.9,.95):
            c=Counter(r['duration_status'] for r in heavy if r['n']==n and r['lambda']==lam)
            rows.append([n,lam,c['duration_check_pass'],c['growth'],c['unresolved_at_limit']])
    tex.append(table(['Full heavy grid: N','Load','Pass','Growth','Inconclusive'],rows))
    unsettled=[r for r in heavy if not usable(r)]
    tex.append(f"Among the {len(unsettled)} nonpassing configuration labels in this grid, {sum(r['scv']==64 for r in unsettled)} have SCV 64 and {sum(r['lambda']==.95 for r in unsettled)} have load 0.95. These concentrations describe the observed diagnostics, not their cause. The saved growth-diagnostic CSV includes first/last-quarter occupancy, service means and mean per-seed service maxima at each cell's final duration. The nominal load times sampled service mean is only an offered-work proxy, because the sample includes warm-up and does not measure the actual arrival rate.")
    diagnostics=[]
    for r in unsettled:
        diagnostics.append({k:r[k] for k in (*IDENTITY,'horizon','warm','duration_status','early_queue','late_queue','growth_seed_count','service_mean','service_max')} | {'load_service_mean_proxy':r['lambda']*r['service_mean']})
    with (R/'growth_diagnostics.csv').open('w',newline='') as f:
        if diagnostics:
            writer=csv.DictWriter(f,diagnostics[0]);writer.writeheader();writer.writerows(diagnostics)
    tex.append(r'\section{Figure 4 replication and targeted audit}\label{sec:fig4audit}')
    fig4=load(F/'fig4_digitized','comparison.csv');rows=[]
    for policy in ('random','stale2','time_based','record_insert'):
        group=[r for r in fig4 if r['policy']==policy]
        rows.append([r'\nolinkurl{'+policy+'}',f"{max(abs(float(r['difference'])) for r in group):.3f}",f"{sum(int(r['within_reading_allowance']) for r in group)}/6"])
    tex.append(r'The earlier comparison extracts vector-stroke centre lines from the 28-page author manuscript of \cit{ref:mitz}, printed page 15. The proposal instead links to the final journal PDF, whose Figure 4 is on printed page 13 (PDF page 8). That figure adds round robin and differs slightly numerically. The audit distinguishes these sources and retains their hashes. Original simulation code and numeric run data are not in hand.')
    tex.append(r'The historical manuscript comparison below uses $T=2,5,10,15,20,25$, $N=100,\lambda=0.9$, and saved 50\,000/5\,000 horizon/warm-up runs. Axis calibration and interpolation across dash gaps give approximate curve readings. The 0.10-unit reading allowance is chosen by this project; it is neither uncertainty supplied by the paper nor a formal equality test. Section 3.4 reports 50\,000 steps with 5\,000 discarded and, in the journal version, three simulations for Figures 1 and 2. Section 3.6 does not separately state Figure 4\textquotesingle s duration or seed count. Our runs use continuous simulation-time units; applying the earlier duration to Figure 4 is a replication assumption.')
    tex.append(table(['Policy','Maximum absolute discrepancy','Within reading allowance + simulation half-width'],rows))
    tex.append(r'Ordering and broad shape agree. Random routing and record insert agree at all six manuscript intervals within the stated allowance; the historical time-based discrepancy reaches 0.202 time units. These values describe the archived comparison, including its with-replacement two-choice baseline. They are not results for the paper\textquotesingle s distinct-sampling convention.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=.9\linewidth]{fig4_numerical.pdf}\caption{Historical author-manuscript comparison: approximate extracted curves (dashes) and archived simulation (solid markers). The two-choice simulation samples with replacement; the distinct-sampling audit is reported separately. Error bars are simulation 95\% seed half-widths.}\end{figure}')

    audit_dir=F/'fig4_audit';audit=load(audit_dir)
    journal={r['policy']:float(r['journal_raster_estimate']) for r in load(audit_dir,'journal_extraction.csv')}
    raster=load(audit_dir,'raster_extraction.csv')
    phase=json.loads((audit_dir/'manifest.json').read_text())['phase_checks']
    tex.append(r'\subsection{Sampling convention and source extraction}')
    tex.append(r'The simulation footnotes in both sources specify sampling without replacement (manuscript p.~4; journal p.~10). The main grids draw the two candidates independently, permitting duplicates. This is a confirmed fidelity mismatch for the Figure 4 two-choice comparison. An isolated wrapper corrects only duplicate second candidates using a separate random stream, preserving arrivals, sizes, first candidates and tie draws. It leaves the production model and main-grid results unchanged.')
    tex.append(f"The bounded audit preserves {len(load(audit_dir,'per_seed.csv'))} seed rows: ten paired seeds for each sampling convention at $T=2,10,25$, plus ten time-based runs at $T=25$, all at $N=100,\\lambda=0.9$ and 50\\,000/5\\,000 duration/warm-up. These are fixed-duration replication measurements, not additional duration-reviewed budget points. The table reports seed half-widths and paired half-widths; changes are distinct minus with replacement.")
    rows=[]
    def audit_value(r,metric,half):return f"${float(r[metric]):.4f}\\pm{float(r[half]):.4f}$"
    for t in (2,10,25):
        before=find(audit,policy='stale2',interval=t,sampling='with_replacement')
        after=find(audit,policy='stale2',interval=t,sampling='without_replacement')
        rows.append([t,audit_value(before,'mean','mean_half_width'),audit_value(after,'mean','mean_half_width'),audit_value(after,'sampling_change','sampling_change_half_width')])
    tex.append(table(['T','With replacement','Distinct candidates','Paired change'],rows))
    distinct=find(audit,policy='stale2',interval=25,sampling='without_replacement')
    tex.append(f"At $T=25$, the journal two-choice curve reads approximately {journal['stale2']:.3f}, versus {float(distinct['mean']):.3f} with distinct candidates, a gap of {journal['stale2']-float(distinct['mean']):.3f}. Sampling convention and source version account for part of the historical discrepancy. Distinct sampling changes performance in both directions in these stale-board runs; it is not a universal improvement. It cannot explain the time-based gap because that rule does not use the two candidate draws.")
    tex.append(f"An independent extraction uses Poppler rasterization at 600 dpi, pixel-detected axis ticks and local black-pixel centroid fits. It uses neither the legacy MuPDF stroke indices nor their curve coordinates. Across all four manuscript curves at $T=10,25$, its largest difference from the vector readings is {max(abs(float(r['raster_minus_vector'])) for r in raster):.4f}. A separate calibration reads the scanned journal figure at $T=25$. Nine fits per point vary the pixel threshold and window width; their spread measures method sensitivity, not uncertainty in the original experiments. Plot readings below retain extra decimals for arithmetic, not equivalent source precision.")

    tex.append(r'\subsection{Time-based logic and remaining discrepancy}')
    tex.append(r'For report fractions $b_i$, the published rule is $t_0=0$, $t_k=t_{k-1}+\lambda^{-1}\sum_{i<k}b_i$; at age in $[t_k,t_{k+1})$, eligible workers have posted count at most $k$. With $N=4,\lambda=1/2$ and posted counts $[0,0,1,3]$, the first thresholds are $1,2.5,4$. Counts $[2,2,4,4]$ instead give $t_1=t_2=0,t_3=1,t_4=2$, requiring empty low bins to be skipped immediately.')
    tex.append(f"Tests construct report snapshots through actual assignments and exercise the production routing branch. All {phase['total_probes']:,} routing probes over {phase['hand_cases']} hand-calculated snapshot/age cases pass, including exact boundaries, empty bins, worker permutations and phase reset. A control verifies that correcting two-choice samples leaves time-based routes unchanged. These finite checks identify no threshold bug; they are not a proof for every state or a check of the original author\\textquotesingle s code.")
    reference=load(F/'time_based_reference','comparison.csv')
    if not all(int(r['ci_overlap']) for r in reference):raise ValueError('Independent time-based reference disagrees')
    control=find(audit,policy='time_based',interval=25,sampling='with_replacement')
    renewal=find(reference,interval=25)
    doubled=find(data['fig4_exact'],policy='time_based',interval=25)
    rows=[['Author-manuscript curve (raster)',f"{next(float(r['raster_estimate']) for r in raster if r['policy']=='time_based' and float(r['interval'])==25):.3f}"],
          ['Journal curve (raster)',f"{journal['time_based']:.3f}"],
          ['New audit, 50,000/5,000',audit_value(control,'mean','mean_half_width')],
          [f"Main simulator, {doubled['horizon']:,.0f}/{doubled['warm']:,.0f}",f"${doubled['mean']:.4f}\\pm{2.262*doubled['mean_se']:.4f}$" if usable(doubled) else latency(doubled)],
          ['Independent service-clock engine',audit_value(renewal,'reference_mean','reference_half_width')]]
    tex.append(table(['Time-based, T=25','Mean or approximate plot reading'],rows))
    tex.append(f"The audit independently replays FIFO departures from the recorded routes; complete-response means match the simulator within $10^{{-8}}$. Including only measured arrivals completed by the horizon changes the mean by {float(control['completed_arrival_mean_change']):.6f}; capping responses at the horizon changes it by {float(control['censored_arrival_mean_change']):.6f}. Both tested effects are below 0.001 and move the mean farther from the journal reading. They do not rule out every possible original measurement convention.")
    tex.append(r'The independent engine uses renewal service clocks and queue-area estimates through Little\textquotesingle s law. Its checks at $T=10,25$ agree with the main simulator within sums of seed half-widths, but both engines share the same interpretation of the phase rule. Queue-area measurements also have finite-window boundary effects. Neither engine agreement nor a duration check proves exact replication.')
    tex.append(f"The journal time-based reading remains about {journal['time_based']-float(control['mean']):.3f} above the new audit mean at $T=25$. The audit confirms a two-choice sampling mismatch and passes the tested time-based logic, extraction and replay checks, while leaving the cause of this numerical gap unresolved. It supplies no basis for changing the thresholds, widening tolerances, or attributing an error to the paper. Source hashes, per-seed data and the full audit are retained in \\nolinkurl{{results/full/fig4_audit}} and \\nolinkurl{{docs/figure4_audit.md}}.")
    tex.append(r'\section{Exponential service and communication budgets}')
    exp=unique([r for name in ('exponential_all','sparse_all','lsq_faithful','pull_published') for r in data[name] if r['dist']=='exp' and r['n']==100 and r['lambda']==.9])
    rows=[]
    specs=[('Random',dict(policy='random')),('Round robin',dict(policy='round_robin')),('Record insert, T=10',dict(policy='record_insert',interval=10,timing='sync')),('Every K=2 completions',dict(policy='count_report',completions=2)),('MSR-ET, K=3',dict(policy='msr_et',completions=3)),('JIQ',dict(policy='jiq')),('Fresh two-choice',dict(policy='fresh2')),('Always-go-left',dict(policy='fresh2_left'))]
    for name,fields in specs:
        r=find(exp,**fields);rows.append([name,f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Rule, N=100 and load 0.9','Messages/job','Mean','p99'],rows))
    tex.append(r'The comparisons support a budget-dependent answer rather than one winning feedback type. Completion-count and MSR error reports can be effective below JIQ\textquotesingle s cost, while idle notifications provide low delay near their own reporting rate. These are results for tested configurations. Frontiers use measured costs and point estimates; they do not make every adjacent point a statistically distinct winner.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{final_exponential.pdf}\caption{Duration-reviewed exponential results, $N=100,\lambda=0.9$. Record insert uses synchronous reports; faithful LSQ uses $d=2$. Growing/inconclusive cells and exact-size work oracles are excluded.}\end{figure}')
    tex.append(r'\section{Faithful sampling and published pull}')
    rows=[]
    for d in (1,2,4):
        r=find(data['lsq_faithful'],policy='lsq_sample_d',n=100,**{'lambda':.9},sample_d=d)
        rows.append([f'LSQ-Sample({d})',f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
        periodic=find(data['lsq_faithful'],policy='record_insert',n=100,**{'lambda':.9},interval=1/(2*d*.9))
        rows.append([f'Periodic record insert, nominal cost {2*d}',f"{periodic['messages_per_job']:.3f}",latency(periodic),latency(periodic,'p99')])
    tex.append(table(['Rule, N=100 and load 0.9','Messages/job','Mean','p99'],rows))
    tex.append(r'Integer $d\ge1$ provides no operating point below two messages/job in this accounting. The sparse one-worker approximation remains a separate comparison. The periodic rows match the nominal $2d$ budget; actual message rates are displayed. At high sampling costs, retaining a board and routing globally can outperform choosing only among fresh probes; this does not transfer the original paper\textquotesingle s stability theorem to this model.')
    rows=[]
    for policy in ('pull_rcpb','pull_rcpb_c1'):
        for rate in (.1,.5,2,10,20):
            r=find(data['pull_published'],policy=policy,n=100,**{'lambda':.9},dist='exp',pull_rate=rate)
            rows.append([('$c=N$' if policy=='pull_rcpb' else '$c=1$')+f', rate {rate:g}',f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Published pull, N=100 and load 0.9','Messages/job','Mean','p99'],rows))
    tex.append(r'The published protocol study has 348 configurations and 3\,480 seed rows before duration extensions: both token capacities across the six exponential settings and 48 heavy-tailed settings. Exponential runs also test reminder rates 10 and 20. The earlier suppression variant is not used as a substitute for this protocol. Duplicate and full-memory reminders cost messages even when they do not change stored tokens. The finite model compares logical token capacity and measured communication, not a theorem about asymptotic delay or physical dispatcher memory usage.')
    tex.append(r'\section{Heavy tails and prediction quality}')
    tex.append(r'The baseline full grid contains 144 workload settings, 41 policy configurations per setting, and 59\,040 per-seed rows. Published pull is added separately. The original MSR heavy suite covers only $N=32,\lambda=0.9$; its results are not generalized to the other five settings without experiments.')
    comparisons=[];rows=[]
    for n in (32,100):
        for lam in (.7,.9,.95):
            entry=[n,lam]
            for pred in ('alpha','exp'):
                wins=valid=0
                for dist in ('lognormal','bounded_pareto'):
                    for scv in (1,4,16,64):
                        common=dict(n=n,**{'lambda':lam},dist=dist,scv=scv,prediction=pred,interval=2)
                        w=find(heavy,policy='ll_total',**common);c=find(heavy,policy='record_insert',**common)
                        good=usable(w) and usable(c);ratio=w['mean']/c['mean'];valid+=good;wins+=good and ratio<1
                        comparisons.append({**common,'work_mean':w['mean'],'count_mean':c['mean'],'ratio':ratio,'usable':int(good),'work_cost':w['messages_per_job'],'count_cost':c['messages_per_job'],'work_horizon':w['horizon'],'count_horizon':c['horizon']})
                entry.append(f'{wins}/{valid}')
            rows.append(entry)
    with (R/'work_count_comparison.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,comparisons[0]);writer.writeheader();writer.writerows(comparisons)
    tex.append(table(['N','Load',r'$\alpha$: work lower / usable', 'Exponential: work lower / usable'],rows))
    tex.append(r'This compares periodic predicted work with count record insert at the same nominal $T=2$ budget. Actual costs and final horizons are retained in the comparison CSV; separately extended runs can have slightly different measured costs. Both cells must pass the duration check. Counts describe lower mean point estimates, not significance tests. Good predictions support the proposal\textquotesingle s work-aware hypothesis more broadly than exponential noise does.')
    rows=[]
    for pred in ('alpha','exp'):
        for policy in ('ll_total','ll_updated','ll_none'):
            r=find(heavy,n=32,**{'lambda':.9},dist='lognormal',scv=16,prediction=pred,policy=policy,interval=2 if policy=='ll_total' else 10)
            rows.append([pred+', '+r'\nolinkurl{'+policy+'}',f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Lognormal SCV 16, N=32, load 0.9','Messages/job','Mean','p99'],rows))
    tex.append(r'Periodic rebuilding can retain or exceed the performance of completion-based rebuilding with fewer messages in selected settings. The result should not be read as universal dominance. Rebuilding only workers that complete differs from periodically refreshing workers held by long jobs. Regret and report-age profiles help interpret this, but do not by themselves establish the causal mechanism.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{heavy_final_ratios.pdf}\caption{Reviewed mean-response ratio: periodic predicted work divided by count record insert, both $T=2$. Only pairs passing duration checks are shown.}\end{figure}')
    tex.append(r'\section{Design details and diagnostics}')
    rows=[]
    for n in (32,100):
        for lam in (.7,.9,.95):
            rs=[find(data['ties_large'],n=n,**{'lambda':lam},policy='record_insert',ties=ties,interval=interval) for ties,interval in (('fixed',10),('fixed',1000),('random',1000))]
            rr=find(data['ties_large'],n=n,**{'lambda':lam},policy='round_robin')
            rows.append([n,lam,*[latency(r) for r in rs],latency(rr)])
    tex.append(table(['N','Load','Fixed T=10','Fixed T=1000','Random T=1000','Round robin'],rows))
    tex.append(r'Fixed and random ties were swept over $T=10,20,50,100,200,500,1000$ at all six exponential settings, with 50\,000/10\,000 baseline duration and warm-up before duration checks. Without any refresh, fixed-order record insert is exactly cyclic from an empty board; a deterministic test verifies this. Finite reports reset unequal counts, so finite-$T$ results need not equal round robin or approach it monotonically.')
    variants=data['variants'];rows=[]
    for timing,age in (('sync',0),('staggered',0),('staggered',1)):
        r=find(variants,suite='variants',policy='record_insert',timing=timing,ties='random',age_correct=age)
        rows.append([timing+(' + age' if age else ''),f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Record insert, N=100, load 0.9, T=10','Messages/job','Mean','p99'],rows))
    rows=[]
    for overtime in ('floor','mean1'):
        r=find(variants,suite='overtime',policy='ll_total',interval=2,overtime=overtime)
        rows.append([overtime,f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Overdue-head rule, lognormal SCV 16, exponential noise','Messages/job','Mean','p99'],rows))
    tex.append(r'The timing suite also compares shared and independent exponential clocks. Age correction reduces the bias toward recently refreshed count entries. The overdue-head comparison is narrower: it tests floor-at-zero versus retaining one predicted unit at reports for a head job whose prediction has expired, primarily at $N=32,\lambda=0.9$ under noisy lognormal service. It does not establish an optimal residual-life estimator.')
    diag=load(F/'diagnostics_final');rows=[]
    for pred in ('alpha','exp'):
        for policy in ('ll_total','ll_updated'):
            r=next(r for r in diag if r['kind']=='overall' and r['prediction']==pred and r['policy']==policy and r['interval']==('2' if policy=='ll_total' else '10'))
            rows.append([pred+', '+r'\nolinkurl{'+policy+'}',f"{float(r['selected_error']):.2f}",f"{float(r['mean_error']):.2f}"])
    tex.append(table(['Finite-window diagnostic, lognormal SCV 16','Selected-worker error','All-worker error'],rows))
    rows=[]
    for name,fields in (('Stale two-choice T=10',dict(policy='stale2',interval=10)),('Record insert T=10',dict(policy='record_insert',interval=10,timing='sync')),('Fresh two-choice',dict(policy='fresh2')),('Always-go-left',dict(policy='fresh2_left')),('JIQ',dict(policy='jiq')),('LSQ-Sample(2)',dict(policy='lsq_sample_d',sample_d=2))):
        r=find(exp,**fields);rows.append([name,latency(r,'regret_all'),latency(r,'regret_examined')])
    tex.append(table(['Routing diagnostic, exponential N=100, load 0.9','Global work regret','Candidate-pool regret'],rows))
    tex.append(r'Regret is the chosen worker\textquotesingle s true remaining work minus the smallest true work before assignment, either across all workers or among the policy\textquotesingle s eligible routing candidates. These values use each rule\textquotesingle s latest checked run. A random fallback with a single eligible candidate has zero candidate-pool regret even when global regret is high; pool regret is not a common-information ranking of all policies.')
    rate=lambda policy,field:float(next(r for r in diag if r['kind']=='overall' and r['dist']=='exp' and r['policy']==policy)[field])
    tex.append(f"The separate fixed-window observer finds distinct-worker minimum-score ties on {100*rate('record_insert','distinct_score_tie_rate'):.1f}\\% of record-insert decisions and {100*rate('fresh2','distinct_score_tie_rate'):.1f}\\% of fresh two-choice decisions. JIQ instead selects uniformly from multiple eligible workers on {100*rate('jiq','uniform_multiple_rate'):.1f}\\% of arrivals. These have different denominators and are descriptive rates, not interchangeable tie measures.")
    tex.append(r'The historical \texttt{estimate\_error} is absolute work error at the selected worker on measured arrivals. It is choice-conditioned. The historical \texttt{tie\_rate} includes warm-up and may count repeated samples of one worker. The new observer measures errors at every worker on arrivals and groups them by time since the last actual report, not time since the last assignment. It also measures minimum-score ties among distinct workers after warm-up and separately counts uniform choices from multiple eligible workers. These observers never change routing. Diagnostic profiles use ten fixed-window seeds and are descriptive measurements, not additional stationary-latency claims. Seed-level averages, rather than worker observations, determine their intervals.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{report_age_error.pdf}\caption{Absolute work-estimation error across workers, grouped by report age. Diagnostic runs use lognormal SCV 16, $N=32,\lambda=0.9$, total horizon 10\,000 and warm-up 2\,000.}\end{figure}')
    heldout=load(F/'calibration_convergence');held_status={r['policy']:r for r in load(F/'calibration_convergence','outcomes.csv')}
    rows=[]
    for policy in ('ll_error','ll_total','ll_updated','ll_none'):
        status=held_status[policy]
        row=max((typed(r) for r in heldout if r['policy']==policy),key=lambda r:r['horizon'])
        row['duration_status']=status['status']
        rows.append([r'\nolinkurl{'+policy+'}',f"{row['messages_per_job']:.3f}",latency(row),latency(row,'p99')])
    tex.append(r'\subsection{Held-out exploratory trigger}')
    tex.append(table(['Lognormal SCV 16, exponential noise','Messages/job','Mean','p99'],rows))
    tex.append(r'An earlier five-seed pilot selected work-error threshold 0.5 for a nominal 0.25-message/job cap. The new duration audit preserves disjoint test seeds 6--15 and keeps that threshold fixed. This implementation checks work error at actual completion events; it is not a continuously monitored error trigger. The periodic comparator uses a preselected interval $1/(0.9\times0.25)$. This is a near-budget comparison because the trigger need not use exactly the cap. Results do not establish a new reporting rule; growing or inconclusive policies retain their labels.')
    tex.append(r'\section{Optional extensions}')
    multi=load(F/'multi_convergence','per_seed.csv');groups=defaultdict(list)
    for r in multi:groups[r['policy'],r['dispatchers'],r['target_budget']].append(r)
    rows=[]
    for d in (1,2,4,8):
        vals=[]
        for policy in ('local_ri2','local_ri_all'):
            group=groups[policy,str(d),'0.1'];h=max(float(r['horizon']) for r in group);group=[r for r in group if float(r['horizon'])==h]
            vals.append(f"{statistics.mean(float(r['mean']) for r in group):.2f}")
        rows.append([d,*vals])
    tex.append(table(['Dispatchers, approximately 0.1 messages/job','Local RI-2 mean','Local full-scan mean'],rows))
    tex.append(r'Each dispatcher sees its own assignments. A worker report to $D$ dispatchers costs $D$ messages, and the interval scales with $D$ to hold nominal cost fixed. All 28 multiple-dispatcher configurations pass a duration comparison in the saved check. Comparing two local entries can be preferable when full scans herd on partial histories; the result is scoped to the tested $N=32,\lambda=0.9$ fan-out model.')
    ode=load(F,'mean_field.csv');rows=[]
    for interval in (2,5,10,20):
        row=[interval]
        for policy in ('stale2','ri2'):
            o=next(r for r in ode if r['policy']==policy and float(r['interval'])==interval)
            s=find(data['exponential_all'],policy=policy,n=100,**{'lambda':.9},interval=interval)
            row.extend([f"{float(o['mean_response']):.3f}",latency(s)])
        rows.append(row)
    tex.append(table(['T','Stale two-choice ODE','Simulation','RI-2 ODE','Simulation'],rows))
    tex.append(r'The mean-field extension tracks true queue and posted count with a truncated state space, solves the stale two-choice equations, and adapts them to RI-2. The saved solver checks mass, positivity and boundary probability. Its agreement with finite $N=100$ supports this approximation at the tested load; it is not a finite-system error bound.')
    (ROOT/'docs/final_results.tex').write_text('\n\n'.join(tex)+'\n')
    # Render comparisons exclusively from reviewed passing cells.
    os.environ.setdefault('MPLCONFIGDIR',str(R/'.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,3.8))
    for policy in ('record_insert','count_report','msr_et','jiq','fresh2','lsq_sample_d','pull_rcpb','pull_rcpb_c1'):
        series=sorted((r for r in exp if r['policy']==policy and usable(r) and (policy!='lsq_sample_d' or r['sample_d']==2) and (policy!='record_insert' or r['timing']=='sync' and not r['age_correct'] and r['ties']=='random')),key=lambda r:r['messages_per_job'])
        for ax,metric in zip(axes,('mean','p99')):
            ax.errorbar([r['messages_per_job'] for r in series],[r[metric] for r in series],yerr=[2.262*r[metric+'_se'] for r in series],marker='o',markersize=3,capsize=2,label=policy)
    for ax,metric in zip(axes,('mean','p99')):ax.set(xscale='log',yscale='log',xlabel='Measured messages per job',ylabel=metric+' response');ax.grid(alpha=.2)
    axes[1].legend(fontsize=6,bbox_to_anchor=(1.02,1),loc='upper left');fig.tight_layout();fig.savefig(ROOT/'docs/figures/final_exponential.pdf');plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(9,6),sharex=True,sharey=True)
    for i,dist in enumerate(('lognormal','bounded_pareto')):
        for j,pred in enumerate(('alpha','exp')):
            ax=axes[i,j]
            for n in (32,100):
                for lam,color in zip((.7,.9,.95),('C0','C1','C2')):
                    pts=sorted((r for r in comparisons if r['usable'] and r['n']==n and r['lambda']==lam and r['dist']==dist and r['prediction']==pred),key=lambda r:r['scv'])
                    ax.plot([r['scv'] for r in pts],[r['ratio'] for r in pts],marker='o',linestyle='-' if n==32 else '--',color=color,label=f'N={n}, λ={lam}')
            ax.axhline(1,color='gray',linewidth=.8);ax.set(xscale='log',yscale='log',xlabel='SCV',ylabel='Mean ratio: work / count',title=dist+', '+pred);ax.grid(alpha=.2)
            ax.set_xticks([1,4,16,64],['1','4','16','64'])
    axes[0,1].legend(fontsize=6,ncol=2);fig.tight_layout();fig.savefig(ROOT/'docs/figures/heavy_final_ratios.pdf');plt.close(fig)
    print('Generated current report tables and figures')


if __name__=='__main__':main()
