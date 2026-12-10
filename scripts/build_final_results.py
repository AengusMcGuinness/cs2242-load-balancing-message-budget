#!/usr/bin/env python3
"""Generate the report's current tables and figures from duration-reviewed data."""
import csv,json,math,os,statistics,textwrap
from collections import Counter,defaultdict
from pathlib import Path
from final_convergence import typed,IDENTITY
from frontier import label,frontier,WORK,LEGACY_POLICIES
from report_results_layout import organize_results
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
def table(headers,rows,caption,key,columns=None):
    headers=[r'\shortstack{'+r'\\'.join(textwrap.wrap(h,32,break_long_words=False,break_on_hyphens=False))+'}' if len(h)>32 else h for h in headers]
    return '\n'.join([r'\begin{table}[htbp]\centering\small',r'\caption{'+caption+'}',r'\label{tab:'+key+'}',r'\begin{tabular}{'+(columns or ('l'+'r'*(len(headers)-1)))+'}',r'\toprule', ' & '.join(headers)+r'\\\midrule',*[ ' & '.join(map(str,row))+r'\\' for row in rows],r'\bottomrule\end{tabular}\end{table}'])
POLICY_NAMES = {'ll_total': 'Periodic work', 'll_updated': 'Completion work',
                'll_none': 'No-report work', 'll_error': 'Work-error trigger'}
PREDICTION_NAMES = {'alpha': 'Bounded noise', 'exp': 'Exp. noise'}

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
    tex.append('We rerun every saved single-dispatcher configuration for longer durations, keeping ten seeds at each duration. A comparison passes only when both consecutive durations have no growth flag and the changes in mean and p99 are no larger than the sums of their approximate 95\\% interval half-widths. Here the half-width is the number following $\\pm$ in a reported interval. Growth flags at two consecutive durations give the outcome \\emph{growth}. Otherwise we keep doubling, up to 16 times the original horizon or 320\\,000 total time units, whichever is smaller. A case that reaches this cap without passing is \\emph{inconclusive}. Identical cached runs are reused rather than simulated again, including count-only runs repeated under different prediction labels.')
    tex.append(table(['Study','Pass','Growth','Inconclusive'],rows,'Duration-check outcomes by saved study.','coverage'))
    tex.append(f"Across {sum(counts.values()):,} configuration labels, {counts['duration_check_pass']:,} pass the empirical duration check, {counts['growth']:,} show repeated growth, and {counts['unresolved_at_limit']:,} remain inconclusive at the cap. Some count-only simulations are listed under several prediction labels; those labels reuse the same runs. These counts cover the full saved audit archive, including the two earlier protocol variants. Current latency figures and frontiers exclude those variants as well as growth and inconclusive cells. Passing a finite check is not proof of stationarity or stability.")
    tex.append('The growth flag is a check for increasing queues within the measurement window. At each arrival we record the average number of jobs per worker. We flag growth if the average in the last quarter of the window exceeds $1.2$ times the first-quarter average plus $0.2$. This rule detects a persistent increase over the observed window; it does not prove instability. For example, random routing in our model has a stable long-run queue distribution whenever $\\lambda<1$ and service sizes have a finite second moment. Each worker is an M/G/1 queue: Poisson arrivals, a general service-time distribution, and one server. Its mean response is\n\\[\n \\E[R_{\\mathrm{random}}]=1+\\frac{\\lambda(1+C^2)}{2(1-\\lambda)}.\n\\]\nAt $C^2=64$ and $\\lambda=0.95$, this equals 618.5. Even a stable system can therefore have long delays and take a long time to settle. Per-run queue changes and maximum job sizes are saved for inspection.')
    heavy=data['heavy_full_grid'];rows=[]
    for n in (32,100):
        for lam in (.7,.9,.95):
            c=Counter(r['duration_status'] for r in heavy if r['n']==n and r['lambda']==lam)
            rows.append([n,lam,c['duration_check_pass'],c['growth'],c['unresolved_at_limit']])
    tex.append(table(['Full heavy grid: N','Load','Pass','Growth','Inconclusive'],rows,'Duration-check outcomes in the full heavy-tail grid, by worker count and load.','heavy-duration'))
    unsettled=[r for r in heavy if not usable(r)]
    tex.append(f"Among the {len(unsettled)} nonpassing configuration labels in this grid, {sum(r['scv']==64 for r in unsettled)} have SCV 64 and {sum(r['lambda']==.95 for r in unsettled)} have load 0.95. These concentrations describe the observed diagnostics, not their cause. The saved growth-diagnostic CSV includes first/last-quarter occupancy, service means and mean per-seed service maxima at each cell's final duration. Multiplying nominal load by the observed average job size gives a rough workload diagnostic; it includes warm-up jobs and does not account for the observed arrival rate.")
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
    tex.append('This appendix checks how closely our simulator reproduces Figure~4 of Mitzenmacher \\cit{ref:mitz}. The original simulation code and numeric results are unavailable, so we estimate the published values by reading the plotted curves. There are two source versions. Our earlier extraction used the author manuscript (28 pages, Figure~4 on printed page~15); the proposal cites the final journal version (Figure~4 on printed page~13, PDF page~8). The journal figure adds round robin and differs slightly numerically. We keep these versions separate and record file hashes to identify exactly which PDFs were used.')
    tex.append("The earlier manuscript comparison uses $T=2,5,10,15,20,25$, $N=100$, $\\lambda=0.9$, horizon $H=50{,}000$, and warm-up $w=5{,}000$. We calibrate the plot axes and interpolate across gaps in dashed lines to estimate curve values. The project allows 0.10 response-time units for plot-reading error. This is our chosen allowance, not a confidence interval reported by the paper. The paper gives a 50,000/5,000 duration/warm-up setting in Section~3.4 for Figures~1 and~2; the journal version also specifies three simulations there. Section~3.6 does not separately give Figure~4's duration or seed count. Using the earlier duration for Figure~4 is therefore a replication assumption.")
    tex.append(table(['Policy','Maximum absolute discrepancy','Within reading allowance + simulation half-width'],rows,'Historical comparison with six intervals per author-manuscript curve. The reading allowance is project-defined.','historical-fig4'))
    tex.append(r'Ordering and broad shape agree. Random routing and record insert agree at all six manuscript intervals within the stated allowance; the historical time-based discrepancy reaches 0.202 time units. Table~\ref{tab:historical-fig4} describes the archived comparison, including its with-replacement two-choice baseline. Figure~\ref{fig:fig4corrected} instead uses the corrected distinct-worker two-choice audit results at $T=2,10,25$; no two-choice simulation points are supplied at the other intervals. The other simulated policy series retain their archived values. Thus the historical two-choice discrepancy summary in the table does not describe the corrected series in the figure.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=.9\linewidth]{fig4_corrected.pdf}\caption{Author-manuscript comparison with corrected distinct-worker sampling for stale two-choice. Dashed curves are approximate manuscript readings; solid markers are simulation means. Two-choice uses only the audited $T=2,10,25$ points; the other policies use archived six-interval results. Lines connect measured points. All simulations use $N=100$, $\lambda=0.9$, horizon 50\,000 and warm-up 5\,000. Error bars are approximate 95\% seed half-widths. The published source is the author manuscript, not the journal plot; the time-based discrepancy remains unresolved.}\label{fig:fig4corrected}\end{figure}')

    audit_dir=F/'fig4_audit';audit=load(audit_dir)
    journal={r['policy']:float(r['journal_raster_estimate']) for r in load(audit_dir,'journal_extraction.csv')}
    raster=load(audit_dir,'raster_extraction.csv')
    phase=json.loads((audit_dir/'manifest.json').read_text())['phase_checks']
    tex.append(r'\subsection{Sampling convention and source extraction}')
    tex.append('Both source versions say the two sampled workers should be distinct (manuscript p.~4; journal p.~10). Our primary experiments draw independently and can select the same worker twice. This is a confirmed difference from the Figure~4 simulation convention. For the audit, we change only duplicate second candidates, drawing a different worker from a separate random stream. Arrival times, job sizes, first candidates, and tie-breaking draws remain unchanged. This isolates the sampling change without replacing the primary experiments.')
    tex.append(f"The bounded audit preserves {len(load(audit_dir,'per_seed.csv'))} seed rows: ten paired seeds for each sampling convention at $T=2,10,25$, plus ten time-based runs at $T=25$, all at $N=100,\\lambda=0.9$ and 50\\,000/5\\,000 duration/warm-up. These are fixed-duration replication measurements, not additional duration-reviewed budget points. The table reports seed half-widths and paired half-widths; changes are distinct minus with replacement.")
    rows=[]
    def audit_value(r,metric,half):return f"${float(r[metric]):.4f}\\pm{float(r[half]):.4f}$"
    for t in (2,10,25):
        before=find(audit,policy='stale2',interval=t,sampling='with_replacement')
        after=find(audit,policy='stale2',interval=t,sampling='without_replacement')
        rows.append([t,audit_value(before,'mean','mean_half_width'),audit_value(after,'mean','mean_half_width'),audit_value(after,'sampling_change','sampling_change_half_width')])
    tex.append(table(['T','With replacement','Distinct candidates','Paired change'],rows,'Effect of distinct candidate sampling on stale two-choice. Intervals use ten seeds; paired changes are distinct minus with replacement.','sampling-audit'))
    distinct=find(audit,policy='stale2',interval=25,sampling='without_replacement')
    tex.append(f"At $T=25$, the journal two-choice curve reads approximately {journal['stale2']:.3f}, versus {float(distinct['mean']):.3f} with distinct candidates, a gap of {journal['stale2']-float(distinct['mean']):.3f}. Sampling convention and source version account for part of the historical discrepancy. Distinct sampling changes performance in both directions in these stale-board runs; it is not a universal improvement. It cannot explain the time-based gap because that rule does not use the two candidate draws.")
    tex.append(f"An independent extraction uses Poppler rasterization at 600 dpi, pixel-detected axis ticks and local black-pixel centroid fits. It uses neither the legacy MuPDF stroke indices nor their curve coordinates. Across all four manuscript curves at $T=10,25$, its largest difference from the vector readings is {max(abs(float(r['raster_minus_vector'])) for r in raster):.4f}. A separate calibration reads the scanned journal figure at $T=25$. Nine fits per point vary the pixel threshold and window width; their spread measures method sensitivity, not uncertainty in the original experiments. Plot readings below retain extra decimals for arithmetic, not equivalent source precision.")

    tex.append(r'\subsection{Time-based logic and remaining discrepancy}')
    tex.append(r'''Let $r$ be the latest synchronous report time. For this policy the posted estimates $\widehat Q_i(r)$ remain unchanged between reports. Let $b_\ell=N^{-1}|\{i\in[N]:\widehat Q_i(r)=\ell\}|$ be the fraction of workers reporting queue length $\ell$, for integers $\ell\ge0$. The elapsed time since that reporting round is $\Delta=t-r$. The published phase thresholds, measured as elapsed time rather than global clock time, are
\[
 \theta_0=0,\qquad
 \theta_k=\theta_{k-1}+\frac{1}{\lambda}\sum_{\ell=0}^{k-1}b_\ell
 \quad(k\ge1).
\]
For $\Delta\in[\theta_k,\theta_{k+1})$, the eligible workers have posted count at most $k$; the policy selects uniformly among them. Here $\ell$ indexes queue-length bins and $k$ indexes routing phases, not workers. With $N=4,\lambda=1/2$ and posted counts $[0,0,1,3]$, the first thresholds are $\theta_1=1,\theta_2=2.5,\theta_3=4$. Counts $[2,2,4,4]$ instead give $\theta_1=\theta_2=0,\theta_3=1,\theta_4=2$, requiring empty low bins to be skipped immediately. These phase thresholds describe elapsed time after a synchronous report; they are not separate worker clocks or the age-corrected record-insert scores of Equation~\ref{eq:age-correction}.''')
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
    tex.append(table(['Time-based, T=25','Mean or approximate plot reading'],rows,'Time-based routing at $T=25$: approximate published readings and independently checked simulation means.','time-based-audit'))
    tex.append(f"The audit independently replays FIFO departures from the recorded routes; complete-response means match the simulator within $10^{{-8}}$. Including only measured arrivals completed by the horizon changes the mean by {float(control['completed_arrival_mean_change']):.6f}; capping responses at the horizon changes it by {float(control['censored_arrival_mean_change']):.6f}. Both tested effects are below 0.001 and move the mean farther from the journal reading. They do not rule out every possible original measurement convention.")
    tex.append("The independent simulator generates service-completion events differently and estimates mean response from time-averaged queue occupancy using Little's law, which relates average jobs in a system to arrival rate times average response time. At $T=10,25$, its means agree with the primary simulator within the sums of their interval half-widths. However, both implementations interpret the time-based routing rule in the same way, and the queue-average measurement has finite-window boundary effects. Their agreement checks part of the implementation, not every assumption needed to reproduce the original paper.")
    tex.append(f"The journal time-based reading remains about {journal['time_based']-float(control['mean']):.3f} above the new audit mean at $T=25$. The audit confirms a two-choice sampling mismatch and passes the tested time-based logic, extraction and replay checks, while leaving the cause of this numerical gap unresolved. It supplies no basis for changing the thresholds, widening tolerances, or attributing an error to the paper. Source hashes, per-seed data and the full audit are retained in \\nolinkurl{{results/full/fig4_audit}} and \\nolinkurl{{docs/figure4_audit.md}}.")
    tex.append(r'\section{Exponential service and communication budgets}')
    exp=unique([r for name in ('exponential_all','sparse_all','lsq_faithful','pull_published') for r in data[name] if r['dist']=='exp' and r['n']==100 and r['lambda']==.9 and r['policy'] not in LEGACY_POLICIES])
    rows=[]
    specs=[('Random',dict(policy='random')),('Round robin',dict(policy='round_robin')),('Record insert, T=10',dict(policy='record_insert',interval=10,timing='sync')),('Every K=2 completions',dict(policy='count_report',completions=2)),('MSR-ET, K=3',dict(policy='msr_et',completions=3)),('JIQ',dict(policy='jiq')),('Fresh two-choice',dict(policy='fresh2')),('Always-go-left',dict(policy='fresh2_left'))]
    for name,fields in specs:
        r=find(exp,**fields);rows.append([name,f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Rule, N=100 and load 0.9','Messages/job','Mean','p99'],rows,'Exponential service at $N=100$, $\\lambda=0.9$. Costs are measured messages per job; intervals are approximate 95\\% seed half-widths.','exponential'))
    tex.append('Table~\\ref{tab:exponential} shows why there is no single winner. At roughly one message per ten jobs, MSR error reports give lower mean and p99 than the listed periodic record-insert setting while using slightly fewer messages. JIQ achieves much lower delay but sends close to one message per job. Fresh two-choice uses four messages per job and is worse than JIQ in this setting. A policy with a low response time may therefore be unattractive under a much smaller communication budget. Figure~\\ref{fig:exponential} plots these tradeoffs using the measured message rates.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{final_exponential.pdf}\caption{Duration-reviewed exponential results, $N=100,\lambda=0.9$. Record insert uses synchronous reports; faithful LSQ uses $d=2$. Growing/inconclusive cells and exact-size work oracles are excluded.}\label{fig:exponential}\end{figure}')
    tex.append(r'\section{Faithful sampling and published pull}')
    rows=[]
    for d in (1,2,4):
        r=find(data['lsq_faithful'],policy='lsq_sample_d',n=100,**{'lambda':.9},sample_d=d)
        rows.append([f'LSQ-Sample({d})',f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
        periodic=find(data['lsq_faithful'],policy='record_insert',n=100,**{'lambda':.9},interval=1/(2*d*.9))
        rows.append([f'Periodic record insert, nominal cost {2*d}',f"{periodic['messages_per_job']:.3f}",latency(periodic),latency(periodic,'p99')])
    tex.append(table(['Rule, N=100 and load 0.9','Messages/job','Mean','p99'],rows,'LSQ-Sample($d$) and periodic record insert at matching nominal budgets, $N=100$, $\\lambda=0.9$.','lsq'))
    tex.append("Table~\\ref{tab:lsq} compares LSQ-Sample($d$) with periodic record insert at the same nominal message budgets. Periodic record insert has lower mean and p99 in all three listed comparisons. This result concerns the tested single-dispatcher model, not the original LSQ paper's more general setting. Since each sample costs a request and a reply, faithful LSQ-Sample($d$) with integer $d\\ge1$ cannot operate below two messages per job. The earlier one-worker probabilistic approximation can reach lower budgets, but it is a different policy retained in the historical data and excluded from final plots and frontiers. Small differences from the nominal periodic costs come from the actual numbers of arrivals and reports.")
    rows=[]
    for policy in ('pull_rcpb','pull_rcpb_c1'):
        for rate in (.1,.5,2,10,20):
            r=find(data['pull_published'],policy=policy,n=100,**{'lambda':.9},dist='exp',pull_rate=rate)
            rows.append([('$c=N$' if policy=='pull_rcpb' else '$c=1$')+f', rate {rate:g}',f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Published pull, N=100 and load 0.9','Messages/job','Mean','p99'],rows,'Published rate-limited pull with token capacities $c=N$ and $c=1$, $N=100$, $\\lambda=0.9$.','pull'))
    tex.append("Table~\\ref{tab:pull} shows the cost of the published idle-reminder protocol. Raising the reminder rate makes an idle token more likely to be available and reduces delay in these rows, but sends more messages. Storing up to $N$ tokens also gives lower delay than storing one at the listed rates. Every reminder counts, including duplicates and messages discarded because token memory is full. A policy that suppresses those reminders would have a different measured cost.\n\nThe study contains 348 configurations and 3\\,480 seed rows before longer-duration checks. It tests both token capacities across six exponential-service settings and 48 heavy-tail settings. Exponential experiments also include reminder rates 10 and 20. Token capacity counts stored worker identities; we do not measure the dispatcher's memory use in bytes.")
    tex.append(r'\section{Heavy tails and prediction quality}')
    tex.append('We next ask whether queue length is still a useful estimate of congestion when job sizes vary widely. The primary heavy-tail suite has 144 workload settings, 41 policy configurations per setting, and 59\\,040 individual-run records. Published pull is evaluated separately. The additional MSR heavy-tail experiments cover only $N=32,\\lambda=0.9$, so they do not establish its behavior at the other worker counts and loads.')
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
    tex.append(table(['N','Load',r'Bounded noise: lower / usable', 'Exp. noise: lower / usable'],rows,'Number of heavy-tail comparisons with lower mean for predicted work than count record insert, out of duration-eligible pairs, at $T=2$.','prediction'))
    tex.append('Table~\\ref{tab:prediction} compares periodic work estimates with count-based record insert, both reporting every $T=2$ time units. Each entry counts how many workload settings give a lower measured mean for work estimates, divided by the number for which both policies pass the duration check. For example, $8/8$ means lower measured mean in all eight usable comparisons, not eight statistically significant improvements. Predictions within $\\pm50\\%$ of the true size help in all 48 comparisons. With exponential prediction noise, the advantage becomes less consistent as load increases. The nominal reporting cost matches within each comparison; actual costs can differ slightly because runs have different checked durations and arrival counts.')
    rows=[]
    for pred in ('alpha','exp'):
        for policy in ('ll_total','ll_updated','ll_none'):
            r=find(heavy,n=32,**{'lambda':.9},dist='lognormal',scv=16,prediction=pred,policy=policy,interval=2 if policy=='ll_total' else 10)
            rows.append([PREDICTION_NAMES[pred]+', '+POLICY_NAMES[policy],f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Lognormal SCV 16, N=32, load 0.9','Messages/job','Mean','p99'],rows,'Work-estimation policies under lognormal service with $C^2=16$, $N=32$, $\\lambda=0.9$.','work-policies'))
    tex.append('Table~\\ref{tab:work-policies} compares the three work-estimation policies under lognormal service. Periodic rebuilding gives lower p99 than rebuilding after every completion in both prediction models, while using about 0.556 rather than 1 message per job. With exponential prediction noise, the p99 values are about 28.5 and 73.8. Sending more reports therefore does not automatically give better estimates where routing needs them. A worker held by a long job is refreshed periodically even when it has no completions to report. The diagnostics below are consistent with this explanation, but do not establish it as the cause. Figure~\\ref{fig:workratios} shows how the work-versus-count comparison changes across loads and size distributions.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{heavy_final_ratios.pdf}\caption{Mean response for periodic work divided by mean response for count record insert, both $T=2$. Values below one favor work estimates. Only pairs passing duration checks are shown.}\label{fig:workratios}\end{figure}')
    tex.append(r'\section{Design details and diagnostics}')
    tex.append(r'The following experiments isolate decisions hidden inside a policy name: how ties are broken, when reports arrive, and how overdue predictions are handled. The final measurements examine estimate error and routing decisions.')
    tex.append(r'\subsection{Tie breaking and report timing}')
    rows=[]
    for n in (32,100):
        for lam in (.7,.9,.95):
            rs=[find(data['ties_large'],n=n,**{'lambda':lam},policy='record_insert',ties=ties,interval=interval) for ties,interval in (('fixed',10),('fixed',1000),('random',1000))]
            rr=find(data['ties_large'],n=n,**{'lambda':lam},policy='round_robin')
            rows.append([n,lam,*[latency(r) for r in rs],latency(rr)])
    tex.append(table(['N','Load','Fixed T=10','Fixed T=1000','Random T=1000','Round robin'],rows,'Record-insert mean response under fixed and random ties, compared with round robin.','ties'))
    tex.append("We compare fixed-order and random tie breaking for $T=10,20,50,100,200,500,1000$ at all six exponential-service settings. A fixed order always chooses the first worker among equal minimum estimates. With no reports and an initially empty system, each assignment increments that worker's count, so this rule cycles through workers exactly like round robin. A deterministic test checks that property. Finite reporting intervals can reset unequal counts, so the rows of Table~\\ref{tab:ties} need not equal round robin or approach it monotonically. Baseline runs use horizon 50\\,000 and warm-up 10\\,000 before the duration checks.")
    variants=data['variants'];rows=[]
    for timing,age in (('sync',0),('staggered',0),('staggered',1)):
        r=find(variants,suite='variants',policy='record_insert',timing=timing,ties='random',age_correct=age)
        rows.append([timing+(' + age' if age else ''),f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Record insert, N=100, load 0.9, T=10','Messages/job','Mean','p99'],rows,'Report timing and age correction at the same nominal message cost, $N=100$, $\\lambda=0.9$, $T=10$.','timing'))
    rows=[]
    for overtime in ('floor','mean1'):
        r=find(variants,suite='overtime',policy='ll_total',interval=2,overtime=overtime)
        rows.append([overtime,f"{r['messages_per_job']:.3f}",latency(r),latency(r,'p99')])
    tex.append(table(['Overdue-head rule, lognormal SCV 16, exponential noise','Messages/job','Mean','p99'],rows,'Overdue-head reconstruction under lognormal service with $C^2=16$ and exponential prediction noise.','overdue'))
    tex.append('Table~\\ref{tab:timing} holds the nominal message rate fixed and changes when reports arrive. Staggered reports roughly double the mean response relative to synchronized reports in this setting. Correcting for estimate age removes most of the penalty. The suite also tests shared and independent exponential reporting clocks.\n\nTable~\\ref{tab:overdue} considers a different issue: what happens when the job in service has already run longer than its prediction? The \\texttt{floor} rule assigns it zero predicted remaining work; \\texttt{mean1} retains one time unit. The latter has slightly lower measured mean and p99 in the listed noisy-lognormal experiment. This is a limited comparison at $N=32,\\lambda=0.9$, not a claim that one unit is the best residual-service estimate.')
    tex.append(r'\subsection{Interpreting estimate error and routing regret}')
    diag=load(F/'diagnostics_final');rows=[]
    for pred in ('alpha','exp'):
        for policy in ('ll_total','ll_updated'):
            r=next(r for r in diag if r['kind']=='overall' and r['prediction']==pred and r['policy']==policy and r['interval']==('2' if policy=='ll_total' else '10'))
            rows.append([PREDICTION_NAMES[pred]+', '+POLICY_NAMES[policy],f"{float(r['selected_error']):.2f}",f"{float(r['mean_error']):.2f}"])
    tex.append(table(['Finite-window diagnostic, lognormal SCV 16','Selected-worker error','All-worker error'],rows,'Selected-worker and all-worker absolute work-estimation error in fixed-window diagnostics.','error'))
    rows=[]
    for name,fields in (('Stale two-choice T=10',dict(policy='stale2',interval=10)),('Record insert T=10',dict(policy='record_insert',interval=10,timing='sync')),('Fresh two-choice',dict(policy='fresh2')),('Always-go-left',dict(policy='fresh2_left')),('JIQ',dict(policy='jiq')),('LSQ-Sample(2)',dict(policy='lsq_sample_d',sample_d=2))):
        r=find(exp,**fields);rows.append([name,latency(r,'regret_all'),latency(r,'regret_examined')])
    tex.append(table(['Routing diagnostic, exponential N=100, load 0.9','Global work regret','Candidate-pool regret'],rows,'Global and candidate-pool work regret under exponential service, $N=100$, $\\lambda=0.9$.','regret'))
    tex.append("Table~\\ref{tab:regret} reports the work differences defined in Equation~\\ref{eq:regret}. Lower values mean the chosen worker has less excess work compared with the relevant alternatives. These results use each policy's latest run that passed the duration check. Candidate-pool regret depends on which alternatives the policy considers: a random fallback that draws one worker has zero regret within that one-worker pool, even if another worker elsewhere is much better. Global regret supplies the common system-wide reference.")
    rate=lambda policy,field:float(next(r for r in diag if r['kind']=='overall' and r['dist']=='exp' and r['policy']==policy)[field])
    tex.append(f"In separate fixed-duration runs, the dispatcher sees ties between distinct workers with equal minimum scores on {100*rate('record_insert','distinct_score_tie_rate'):.1f}\\% of record-insert decisions and {100*rate('fresh2','distinct_score_tie_rate'):.1f}\\% of fresh two-choice decisions. JIQ instead selects uniformly from multiple eligible workers on {100*rate('jiq','uniform_multiple_rate'):.1f}\\% of arrivals. The score-tie rates divide by score-based decisions, whereas the JIQ rate divides by all arrivals. They describe different events and should not be directly ranked.")
    tex.append('The two work-error measurements in Table~\\ref{tab:error} answer different questions. Error at the chosen worker describes estimate quality at the workers selected for arriving jobs; all-worker error describes its estimate quality across the system. They can differ substantially because the dispatcher tends to choose workers it believes are lightly loaded.\n\nFor reproducibility, older CSVs retain their original diagnostic columns. The old \\texttt{estimate\\_error} measures error only at the chosen worker, and the old \\texttt{tie\\_rate} includes warm-up and may count a duplicated sample of one worker as a tie. The new measurements count ties between distinct workers after warm-up, measure error at every worker, and group error by time since an actual report. Adding an assignment does not reset report age. These measurements describe ten fixed-duration runs; their uncertainty is computed across runs rather than by treating worker observations as independent samples. They help interpret behavior but do not establish long-run convergence or causation.')
    tex.append(r'\begin{figure}[t]\centering\includegraphics[width=\linewidth]{report_age_error.pdf}\caption{Absolute work-estimation error across workers, grouped by report age. Diagnostic runs use lognormal SCV 16, $N=32,\lambda=0.9$, total horizon 10\,000 and warm-up 2\,000.}\end{figure}')
    heldout=load(F/'calibration_convergence');held_status={r['policy']:r for r in load(F/'calibration_convergence','outcomes.csv')}
    rows=[]
    for policy in ('ll_error','ll_total','ll_updated','ll_none'):
        status=held_status[policy]
        row=max((typed(r) for r in heldout if r['policy']==policy),key=lambda r:r['horizon'])
        row['duration_status']=status['status']
        rows.append([POLICY_NAMES[policy],f"{row['messages_per_job']:.3f}",latency(row),latency(row,'p99')])
    tex.append(r'\subsection{Held-out exploratory trigger}')
    tex.append(table(['Lognormal SCV 16, exponential noise','Messages/job','Mean','p99'],rows,'Held-out work-error trigger and work-estimation baselines under lognormal service, $C^2=16$, and exponential prediction noise.','heldout'))
    tex.append('We also test whether reporting only when predicted-work error is large can improve on periodic rebuilding. We choose a threshold of 0.5 service-time units using five pilot seeds, targeting at most 0.25 messages per job. We then hold that threshold fixed and evaluate it on separate seeds 6--15, so the test data do not influence calibration. The worker checks the trigger only at actual completions. The periodic comparison uses the preselected interval $T=1/(0.9\\times0.25)$.\n\nThe trigger does not improve on periodic rebuilding in Table~\\ref{tab:heldout}: both its mean and p99 are higher. It uses 0.221 messages per job compared with 0.250 for periodic reporting, so this is a comparison at nearby costs, not exactly equal costs. The negative result is retained rather than tuning the trigger on the test seeds.')
    tex.append(r'\section{Multiple dispatchers and mean-field approximation}')
    tex.append(r'\subsection{Several dispatchers}')
    multi=load(F/'multi_convergence','per_seed.csv');groups=defaultdict(list)
    for r in multi:groups[r['policy'],r['dispatchers'],r['target_budget']].append(r)
    rows=[]
    for d in (1,2,4,8):
        vals=[]
        for policy in ('local_ri2','local_ri_all'):
            group=groups[policy,str(d),'0.1'];h=max(float(r['horizon']) for r in group);group=[r for r in group if float(r['horizon'])==h]
            vals.append(f"{statistics.mean(float(r['mean']) for r in group):.2f}")
        rows.append([d,*vals])
    tex.append(table(['Dispatchers, approximately 0.1 messages/job','Local RI-2 mean','Local full-scan mean'],rows,'Multiple dispatchers with local assignment histories, $N=32$, $\\lambda=0.9$, and nominal cost 0.1 messages per job.','multi'))
    tex.append('Let $D$ be the number of dispatchers. Each knows its own assignments but misses jobs assigned by the others. A worker report is sent to every dispatcher and costs $D$ messages, so we lengthen the reporting interval as $D$ grows to keep nominal total communication fixed. All 28 multiple-dispatcher configurations pass a duration check. Table~\\ref{tab:multi} shows a sharp increase in delay as dispatchers are added. Scanning every estimate can be worse than comparing two when incomplete views repeatedly direct jobs toward the same workers. This conclusion applies to the tested $N=32,\\lambda=0.9$ model with reports sent to all dispatchers.')
    tex.append(r'\subsection{Mean-field approximation}')
    ode=load(F,'mean_field.csv');rows=[]
    for interval in (2,5,10,20):
        row=[interval]
        for policy in ('stale2','ri2'):
            o=next(r for r in ode if r['policy']==policy and float(r['interval'])==interval)
            s=find(data['exponential_all'],policy=policy,n=100,**{'lambda':.9},interval=interval)
            row.extend([f"{float(o['mean_response']):.3f}",latency(s)])
        rows.append(row)
    tex.append(table(['T','Stale two-choice ODE','Simulation','RI-2 ODE','Simulation'],rows,'Mean-field response predictions and finite-system simulation at $N=100$, $\\lambda=0.9$.','ode'))
    tex.append('A mean-field approximation replaces random events at individual workers with deterministic equations for the fraction of workers in each queue state. We track both actual queue length and posted estimate, using a finite maximum state to make the calculation tractable. The resulting ordinary differential equations (ODEs) describe stale two-choice and an adaptation to two-candidate record insert (RI-2). The solver checks that state fractions remain nonnegative, sum to one, and do not put excessive probability at the truncation boundary. Table~\\ref{tab:ode} shows that the predicted means are close to simulation with 100 workers at the tested load. This supports the approximation there, but supplies no bound on its error for a finite system.')
    # Keep the paper's argument separate from the detailed validation record.
    # Both files are generated together so regeneration preserves this layout.
    sections = {}
    for block in tex:
        if block.startswith(r'\section{'):
            title = block.split('}', 1)[0].split('{', 1)[1]
            sections[title] = []
        sections[title].append(block)
    # Build compact comparisons from the same checked rows as the full tables.
    compact = {}
    rows = []
    for pred, prediction_name in (('alpha', 'Bounded'), ('exp', 'Exponential')):
        for policy, update_name in (('ll_total', 'Periodic'), ('ll_updated', 'Completion')):
            r = find(heavy, n=32, **{'lambda': .9}, dist='lognormal', scv=16,
                     prediction=pred, policy=policy, interval=2 if policy=='ll_total' else 10)
            rows.append([prediction_name, update_name, f"{r['messages_per_job']:.3f}",
                         latency(r), latency(r, 'p99')])
    compact['work'] = table(['Predictions', 'Work updates', 'Messages/job', 'Mean', 'p99'], rows,
        r'Periodic versus completion-based work estimates: lognormal service, $C^2=16$, $N=32$, $\lambda=0.9$. Bounded predictions lie within $\pm50\%$ of actual size.',
        'work-comparison', columns='llrrr')
    rows = []
    for timing, age, name in (('sync', 0, 'Synchronized'), ('staggered', 0, 'Staggered'),
                              ('staggered', 1, 'Staggered + age correction')):
        r = find(data['variants'], suite='variants', policy='record_insert', timing=timing,
                 ties='random', age_correct=age)
        rows.append([name, f"{r['messages_per_job']:.3f}", latency(r), latency(r, 'p99')])
    compact['timing'] = table(['Report schedule', 'Messages/job', 'Mean', 'p99'], rows,
        r'Record insert at $N=100$, $\lambda=0.9$, and $T=10$: report timing changes while measured communication is approximately equal.',
        'timing')
    rows = []
    for policy in ('ll_error', 'll_total'):
        r = max((typed(r) for r in heldout if r['policy']==policy), key=lambda r:r['horizon'])
        r['duration_status'] = held_status[policy]['status']
        rows.append([POLICY_NAMES[policy], f"{r['messages_per_job']:.3f}",
                     latency(r), latency(r, 'p99')])
    compact['trigger'] = table(['Policy', 'Messages/job', 'Mean', 'p99'], rows,
        r'Held-out comparison under lognormal service, $C^2=16$, and exponential prediction noise. Message costs are close but not identical.',
        'trigger-comparison')
    summary = {}
    for pred in ('alpha', 'exp'):
        pairs = [r for r in comparisons if r['prediction']==pred and r['usable']]
        summary[pred] = (sum(r['ratio']<1 for r in pairs), len(pairs))
    for policy, fields in (('error', dict(policy='msr_et', completions=3)),
                           ('periodic', dict(policy='record_insert', interval=10, timing='sync')),
                           ('idle', dict(policy='jiq')),
                           ('random', dict(policy='random')),
                           ('round_robin', dict(policy='round_robin'))):
        summary[policy] = find(exp, **fields)
    main_blocks, appendix_blocks = organize_results(sections, compact, summary)
    for filename, blocks in (('final_results.tex', main_blocks),
                             ('report_appendix.tex', appendix_blocks)):
        (ROOT/'docs'/filename).write_text(
            '% Generated by scripts/build_final_results.py.\n' +
            '\n\n'.join(blocks) + '\n')
    # Render comparisons exclusively from reviewed passing cells.
    os.environ.setdefault('MPLCONFIGDIR',str(R/'.mplconfig'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plot_names = {'record_insert': 'Record insert', 'count_report': 'Completion-count',
                  'msr_et': 'MSR error-triggered', 'jiq': 'JIQ', 'fresh2': 'Fresh two-choice',
                  'lsq_sample_d': 'LSQ-Sample(2)', 'pull_rcpb': 'Pull (N tokens)',
                  'pull_rcpb_c1': 'Pull (1 token)'}
    fig,axes=plt.subplots(1,2,figsize=(10,3.8))
    plot_markers = {'record_insert': 'o', 'count_report': 's', 'msr_et': '^',
                    'jiq': 'D', 'fresh2': 'v', 'lsq_sample_d': 'P',
                    'pull_rcpb': 'X', 'pull_rcpb_c1': '*'}
    for policy in ('record_insert','count_report','msr_et','jiq','fresh2','lsq_sample_d','pull_rcpb','pull_rcpb_c1'):
        series=sorted((r for r in exp if r['policy']==policy and usable(r) and (policy!='lsq_sample_d' or r['sample_d']==2) and (policy!='record_insert' or r['timing']=='sync' and not r['age_correct'] and r['ties']=='random')),key=lambda r:r['messages_per_job'])
        for ax,metric in zip(axes,('mean','p99')):
            ax.errorbar([r['messages_per_job'] for r in series],[r[metric] for r in series],yerr=[2.262*r[metric+'_se'] for r in series],marker=plot_markers[policy],markersize=4,capsize=2,label=plot_names[policy])
    for policy, style, name in (('random', ':', 'Random (0 messages)'),
                                 ('round_robin', '-.', 'Round robin (0 messages)')):
        baseline = find(exp, policy=policy)
        if not usable(baseline):
            raise ValueError('Zero-message reference must pass the duration check')
        for ax, metric in zip(axes, ('mean', 'p99')):
            center, half = baseline[metric], 2.262*baseline[metric+'_se']
            ax.axhline(center, color='0.25', linestyle=style, linewidth=1, label=name)
            ax.axhspan(center-half, center+half, color='0.4', alpha=.06)
    for ax,metric in zip(axes,('mean','p99')):ax.set(xscale='log',yscale='log',xlabel='Measured messages per job',ylabel=('Mean response time' if metric=='mean' else 'p99 response time'));ax.grid(alpha=.2)
    axes[1].legend(fontsize=7,bbox_to_anchor=(1.02,1),loc='upper left');fig.tight_layout();fig.savefig(ROOT/'docs/figures/final_exponential.pdf');plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(9,6),sharex=True,sharey=True)
    for i,dist in enumerate(('lognormal','bounded_pareto')):
        for j,pred in enumerate(('alpha','exp')):
            ax=axes[i,j]
            for n in (32,100):
                for lam,color in zip((.7,.9,.95),('C0','C1','C2')):
                    pts=sorted((r for r in comparisons if r['usable'] and r['n']==n and r['lambda']==lam and r['dist']==dist and r['prediction']==pred),key=lambda r:r['scv'])
                    ax.plot([r['scv'] for r in pts],[r['ratio'] for r in pts],marker={.7: 'o', .9: 's', .95: '^'}[lam],linestyle='-' if n==32 else '--',color=color,label=f'N={n}, λ={lam}')
            ax.axhline(1,color='gray',linewidth=.8);ax.set(xscale='log',yscale='log',xlabel='SCV',ylabel='Mean ratio: work / count',title={'lognormal': 'Lognormal', 'bounded_pareto': 'Bounded Pareto'}[dist]+', '+{'alpha': 'bounded noise', 'exp': 'exponential noise'}[pred]);ax.grid(alpha=.2)
            ax.set_xticks([1,4,16,64],['1','4','16','64'])
    axes[0,1].legend(fontsize=6,ncol=2);fig.tight_layout();fig.savefig(ROOT/'docs/figures/heavy_final_ratios.pdf');plt.close(fig)
    print('Generated current report tables and figures')
    from plot_fig4_corrected import plot
    plot()


if __name__=='__main__':main()
