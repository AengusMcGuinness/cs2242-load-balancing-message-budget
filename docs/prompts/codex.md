# Codex Prompts — CS 2242 Final Project

> **Note on log coverage:** The exported Gemini/Antigravity and Codex prompt logs primarily cover December 2026 (plus one early-November Codex session from November 4–5); earlier November development logs were lost and could not be exported. See [key_prompts_and_results.md](key_prompts_and_results.md) for a curated summary of key prompts, LLM outputs, and how each change was verified.

All preserved user prompts sent in Codex conversations associated with this project (`cs2242-load-balancing-message-budget`), in chronological order.

---

## Conversation 1: Complete Proposal Gap Studies
- **Conversation ID:** `01a1a7c3-f6d5-74f0-9ac9-f21dad4a5ae7`
- **Created:** `2026-11-04 13:13:22 -05:00` (`2026-11-04T18:13:22Z`)

### Prompt 1 (`2026-11-04 13:13:22 -05:00`)
> Clone git@github.com:AengusMcGuinness/cs2242-load-balancing-message-budget.git
> Start from main at 8a2cd8e665d9f37b478566e784990652561875fd.
> Read README.md, docs/proposal.tex, docs/report.tex, and
> docs/literature_and_novelty.md before changing anything.
>
> Finish the remaining original-proposal gaps:
> 1. Implement and evaluate faithful LSQ-Sample(d) sampling, with explicit
>    message accounting; distinguish it from the current one-worker
>    probabilistic approximation.>
> Run relevant validation, update the report and README, and commit and push
> the work on a codex/ branch. Avoid unsupported novelty claims.

### Prompt 2 (`2026-11-04 13:55:26 -05:00`)
> Evaluate how faithfully the work being done follows the proposal?

### Prompt 3 (`2026-11-04 19:40:05 -05:00`)
> Sorry, what is the current status? Is this pushed?

### Prompt 4 (`2026-11-04 21:22:12 -05:00`)
> Please commit and push the results

### Prompt 5 (`2026-11-04 21:48:19 -05:00`)
> Can you please review everything one last time?Please thoroughly described for each goal and objective how I have met/exceeded or come short

### Prompt 6 (`2026-11-04 21:55:00 -05:00`)
> Please take those final steps and commit and push

### Prompt 7 (`2026-11-04 23:00:46 -05:00`)
> continue

### Prompt 8 (`2026-11-05 10:27:53 -05:00`)
> Why is the exact numerical reproduction of figure 4 so hard? It seems to repeatedly fail

### Prompt 9 (`2026-11-05 10:32:00 -05:00`)
> Please do just the audit

---

## Conversation 2: Find current status and report
- **Conversation ID:** `01a24d38-1288-7bf0-bf02-89f7a82b0fc1`
- **Created:** `2026-12-06 16:17:32 -05:00` (`2026-12-06T21:17:32Z`)

### Prompt 1 (`2026-12-06 16:17:32 -05:00`)
> w

### Prompt 2 (`2026-12-06 16:20:17 -05:00`)
> what

### Prompt 3 (`2026-12-06 16:22:03 -05:00`)
> is it faithful to the project proposal?

### Prompt 4 (`2026-12-07 13:13:36 -05:00`)
> Can you rewrite the final report in latex in the same style as: are STOC, FOCS, and SODA

### Prompt 5 (`2026-12-07 13:25:06 -05:00`)
> What is a mean point estimate?

### Prompt 6 (`2026-12-07 14:15:59 -05:00`)
> What is a horizon H?

### Prompt 7 (`2026-12-07 14:16:24 -05:00`)
> Why do we need a warm-up period in the simulation?

### Prompt 8 (`2026-12-07 14:22:14 -05:00`)
> Is this structured like a normal conference paper? what is the point of section 1.1?

### Prompt 9 (`2026-12-07 14:25:38 -05:00`)
> What is J= {j : w≤aj ≤H}.

### Prompt 10 (`2026-12-07 14:27:16 -05:00`)
> What does this mean? The plotted frontiers use this point-estimate comparison. They do not imply
>
> statistical significance between neighboring points, nor do they optimize over policies outside the
>
> tested family.

### Prompt 11 (`2026-12-07 14:28:06 -05:00`)
> Where does this come from? Are these common values in the paper? N ∈{32,100}and λ ∈{0.7,0.9,0.95}

### Prompt 12 (`2026-12-07 14:29:42 -05:00`)
> What does this mean? Those work policies are retained as oracle comparisons and excluded
>
> from practical frontiers.

### Prompt 13 (`2026-12-07 14:30:57 -05:00`)
> What is equation 2

### Prompt 14 (`2026-12-07 14:31:44 -05:00`)
> What is a singleton fallback

### Prompt 15 (`2026-12-07 14:32:59 -05:00`)
> What are the "main grids"

### Prompt 16 (`2026-12-07 14:33:45 -05:00`)
> What is appendix B?

### Prompt 17 (`2026-12-07 14:34:24 -05:00`)
> What is appendix A?

### Prompt 18 (`2026-12-07 14:46:47 -05:00`)
> What is MSR?

### Prompt 19 (`2026-12-07 14:48:22 -05:00`)
> How is that different from record insert?

### Prompt 20 (`2026-12-07 14:49:30 -05:00`)
> What is the full scan variant?

### Prompt 21 (`2026-12-07 14:50:03 -05:00`)
> what is synchronous insert?

### Prompt 22 (`2026-12-07 14:51:21 -05:00`)
> What is the age corrected score? I thought they all shared one global clock

### Prompt 23 (`2026-12-07 14:53:26 -05:00`)
> What is B_i(t)?

### Prompt 24 (`2026-12-07 14:54:00 -05:00`)
> Isn't it an estimate? Why dont we use \hat{Q}\_i(t)? Doesn't that make more sense notationlly?

### Prompt 25 (`2026-12-07 14:54:26 -05:00`)
> Can you update the report to make all of the notation clearer

### Prompt 26 (`2026-12-07 15:01:27 -05:00`)
> How can I download this locally and update it and push it? My machine is `ssh macbook`

### Prompt 27 (`2026-12-07 15:06:27 -05:00`)
> Can you go over the readability and clarity of the writing? It is supposed to be accessible to a CS 2242 student who has an undergrad CS degree

### Prompt 28 (`2026-12-07 15:17:37 -05:00`)
> Can you commit and push the updated report from my MacBook? Is this ready to print and review? Is it made clear what I did and my contributiosn are?

### Prompt 29 (`2026-12-07 15:21:17 -05:00`)
> These were the original comments from my professor, on the proposal. How do you think I did:
> "This seems solid as a survey/implementation project. Mostly I'd encourage you to be ambitious -- if the opportunity arises to prove something new or try something different in the implementation (even if it's only heuristic), I'd try for it. The goal is to make this a launching pad for a paper, and a literature review/implementation can do that, but the hope then is that it leads to clear directions/open problem you can follow for future research. 
>
> You may also try to put this in the context of some specific application
>
> or applications -- it may be a bit hard to judge whether the quality of different outcomes is suitable without some specific goal in mind.
> "

### Prompt 30 (`2026-12-07 15:23:42 -05:00`)
> What would the application and future reasech be? What applicaiton would I apply it to?

### Prompt 31 (`2026-12-07 15:26:18 -05:00`)
> Wouldn't a new application kind of chain the report entirely? Would it be possible to apply scheduling to like a vLLM or inference scheduler

### Prompt 32 (`2026-12-07 15:27:40 -05:00`)
> Can you add a short future work section about routing across vLLM replicas, making clear that it hasn't been tested yet, and commit and push the updated report from my MacBook?

### Prompt 33 (`2026-12-07 15:30:33 -05:00`)
> are my tex and pdf files locally up to date (on `ssh macbook`)?

### Prompt 34 (`2026-12-07 15:32:30 -05:00`)
> what are `reports triggered by completions or estimation error`

### Prompt 35 (`2026-12-07 15:34:42 -05:00`)
> How is the estimation-error-triggered? How would the worker know? Does it include its estimate in the job message when it is sent?

### Prompt 36 (`2026-12-07 15:35:22 -05:00`)
> How is the estimation-error-triggered? How would the dispatcher know? Does it include its estimate in the job message when it is sent, and then the worker messages back if the error is too high?

### Prompt 37 (`2026-12-07 15:38:16 -05:00`)
> Can you clarify how the worker mirrors the dispatcher’s estimate and detects the error, then commit and push the updated tex and pdf from my MacBook?

### Prompt 38 (`2026-12-07 15:38:23 -05:00`)
> Can you clarify how the worker mirrors the dispatcher’s estimate and detects the error

### Prompt 39 (`2026-12-07 16:08:07 -05:00`)
> Is this nessecary? We also document an unresolved discrepancy in reproducing a published time-based policy. Does it matter that the numerical values are off by like 6%? Is that not acceptable?

### Prompt 40 (`2026-12-07 16:08:57 -05:00`)
> Was the broad trend recovered?

### Prompt 41 (`2026-12-07 16:22:21 -05:00`)
> What are the earlier approximations?&#x20;
> \item \textbf{Implementation.} A C++20 discrete-event simulator puts periodic reports, idle notifications, completion triggers, fresh probes, sampled updates, and predicted-work estimates in one model. It charges each request, reply, and report explicitly, and keeps published protocols separate from earlier approximations.\
>
> Are those in the final dataset and code? Can I remove them?

### Prompt 42 (`2026-12-07 16:24:18 -05:00`)
> Can you remove those variants from the final plots and frontiers, keep the historical data, simplify that contribution sentence, and rebuild, commit and push the updated report from my MacBook?

### Prompt 43 (`2026-12-07 16:46:15 -05:00`)
> Is this right?
> \item \textbf{Validation and interpretation.} Tests verify queue updates, message accounting, and identical workloads across paired runs. Longer-run checks test whether results settle, and a replication audit compares our simulator against Mitzenmacher's Figure\~4\~\cite{mitzenmacher2000old} (Appendix\~B).\

### Prompt 44 (`2026-12-07 16:55:56 -05:00`)
> what does this mean?
> We also evaluate rebuilding predicted work only at periodic reports.

### Prompt 45 (`2026-12-07 20:19:14 -05:00`)
> Explain this to me:
> Jobs arrive as a Poisson process of total rate $N\lambda$. Successive arrival gaps are independent exponential random variables with mean $1/(N\lambda)$. We normalize the average job service time to one. The load $\lambda$ is therefore the incoming work as a fraction of total service capacity. $\lambda=0.9$ means 90\\% offered load. It does not require every worker to be equally busy.\

### Prompt 46 (`2026-12-07 20:40:19 -05:00`)
> Do these old references matter? Can i delete them? Their code identifiers, also used in older diagnostic plots, are \texttt{ll\\\_total}, \texttt{ll\\\_updated}, and \texttt{ll\\\_none}, respectively. The exploratory work-error trigger, \texttt{ll\\\_error}, checks reconstruction error at actual completions, rather than continuously, and reports when a calibrated threshold is reached.\
> \

### Prompt 47 (`2026-12-07 20:43:42 -05:00`)
> sorry I meant this:
> &#x20;Older diagnostic plots and saved data abbreviate them as \texttt{alpha} and \texttt{exp}. These labels describe prediction error; the actual job sizes can still be lognormal or bounded Pareto. Exact sizes allow remaining work to be reconstructed from assignments alone under the stated model. These policies are retained as idealized, or oracle, comparisons but excluded from practical frontiers because exact sizes may be unavailable at dispatch time. They are reference cases, not proved performance bounds.

### Prompt 48 (`2026-12-07 21:21:14 -05:00`)
> explain: Record insert routes to a worker with minimum estimated count $\widehat Q_i(a_j^{-})$ and increments that estimate.

### Prompt 49 (`2026-12-07 21:22:37 -05:00`)
> what does this mean? An unreported actual completion does not change the ordinary record-insert estimate. 

### Prompt 50 (`2026-12-07 21:23:18 -05:00`)
> What does this mean?
> &#x20;The full-scan variant compares all $N$ stored estimates, whereas the two-candidate variant, denoted RI-2, compares only two sampled workers. 

### Prompt 51 (`2026-12-07 21:26:06 -05:00`)
> Is this true:
> The primary experiment suites draw two candidates with replacement, so both draws can identify the same worker; the published Figure\~4 simulations instead use distinct candidates.

### Prompt 52 (`2026-12-07 21:36:41 -05:00`)
> what does this mean? The implementation's baseline timestamp is therefore the last report or assignment update;

### Prompt 53 (`2026-12-07 21:45:00 -05:00`)
> What is equation 4?

### Prompt 54 (`2026-12-07 22:01:16 -05:00`)
> What is the legacy rule?  For example, if the mirrored estimate is 5, the actual count is 2, and $K=3$, the worker sends a report containing 2. The dispatcher learns about the error through this report; it does not need to know the error beforehand. The worker need not know other workers' queues or the dispatcher's future routing decisions.\
> \
> Exact mirroring assumes immediate, reliable assignments and reports, common timing, and the same virtual-event ordering on both sides. Our single-process simulator stores the actual and estimated states and compares them directly; it does not implement separate networked worker processes. Mirroring describes the distributed protocol assumed by the model. A deployed implementation would need to maintain synchronization despite communication delays or failures.\
> \
> LSQ-Sample($d$) routes using the estimated counts $\widehat Q_i$, increments the destination, then refreshes $d$ distinct uniformly sampled workers \cit{ref:lsq}. Here the integer $d$ is the number of workers sampled per arrival. Each arrival costs $d$ requests and $d$ replies, or $2d$ messages. This is a single-dispatcher continuous-time specialization, not a replication of the paper's slotted heterogeneous experiment. A legacy rule probes one worker before routing with probability $p\in[0,1]$ and costs approximately $2p$ messages per job. It is retained in the historical data and excluded from final plots and frontiers. Consequently, faithful unthrottled LSQ has no operating point below two messages per job in this accounting.\
>
> Does it still matter for my report? 

### Prompt 55 (`2026-12-07 22:14:32 -05:00`)
> How big is the numerical difference against fig 4?

### Prompt 56 (`2026-12-07 22:16:45 -05:00`)
> # Files pasted by the user:
>
> ## "% Generated by scripts/build_final_results.py. \\section{Exponential service and…": /home/aengus/.codex/attachments/60a0f4b3-dda6-4e27-8791-51243771263d/Pasted text.txt
>
> ## My request:
> Are this many tables good? Or is there a better way to present the data?

*(Pasted text omitted: draft LaTeX tables from `build_final_results.py`.)*

### Prompt 57 (`2026-12-07 22:18:24 -05:00`)
> Can you reorganize the results around two main figures and three compact tables, move the supporting tables to appendices, and rebuild, commit and push the updated report from my MacBook?

### Prompt 58 (`2026-12-07 22:25:43 -05:00`)
> Did you use the latest version? What files did you update? Just the final_results.tex and the appendix session. I manually editied the first 8 pages and pushed that

### Prompt 59 (`2026-12-09 22:06:25 -05:00`)
> Explain the access for figure 1

### Prompt 60 (`2026-12-09 22:08:23 -05:00`)
> Explain the axis for figure 1

### Prompt 61 (`2026-12-09 22:12:28 -05:00`)
> I don't see error bands on the graph?

### Prompt 62 (`2026-12-09 22:14:15 -05:00`)
> Is this not overly verbose? Also does it not say what values are plotted for the curves?
> Figure\~\ref{fig:exponential} compares response times across communication budgets for $N=100$ workers at load $\lambda=0.9$. The two panels plot mean and p99 response time against measured messages per job, so lower and farther left is better. Policies with a tunable parameter (reporting interval $T$, trigger threshold $K$, or reminder rate $\mu$) trace curves, whereas fixed-cost policies appear as individual points. Random routing and round robin use zero status messages and appear as horizontal reference lines.\
> \
> \
> \begin{figure}[t]\centering\includegraphics[width=\linewidth]{final_exponential.pdf}\caption{Duration-reviewed exponential results, $N=100,\lambda=0.9$. Record insert uses synchronous reports. Faithful LSQ uses $d=2$. Horizontal lines show random routing and round robin, which use zero messages and cannot be plotted as points on the logarithmic message axis. Shaded bands and error bars show approximate 95\\% seed intervals. Growing/inconclusive cells and exact-size work oracles are excluded.}\label{fig:exponential}\end{figure}\

### Prompt 63 (`2026-12-09 22:15:36 -05:00`)
> Can you find and print actual tested values of T, K, and μ so it's clear what each curve represents?

### Prompt 64 (`2026-12-09 22:20:00 -05:00`)
> What is this?\
> The main comparison uses the published LSQ sampling and continuing-reminder pull implementations. Their detailed matched-budget and token-capacity tables appear in Appendix\~\ref{sec:protocols}. Exact values for the representative exponential policies, including zero-message baselines, are in Appendix\~\ref{sec:exponential-details}. Also is that table of values somewhere? Should I put it beside the graph or below it?

### Prompt 65 (`2026-12-09 22:22:25 -05:00`)
> Can you just add that table right below?

### Prompt 66 (`2026-12-09 22:31:56 -05:00`)
> But aren't the ratios for exponential noise above 1? When we would expect distributiosn that value work estimates to be below 1/

### Prompt 67 (`2026-12-09 22:32:50 -05:00`)
> which graphs use which distirbutions of job size?

### Prompt 68 (`2026-12-09 22:33:36 -05:00`)
> why is the second column in figure 2 all above the line

### Prompt 69 (`2026-12-09 22:34:20 -05:00`)
> but they have exponential noise? Doesn't that mean work estimates should be better

### Prompt 70 (`2026-12-09 22:34:50 -05:00`)
> What are the actual policies? Aren't completion and periodic not explicitly listed

### Prompt 71 (`2026-12-09 22:39:59 -05:00`)
> Can you analyze my report? It seems a little weak. Are there any CS systems or schedulers that i could improve with my queue theory results?

### Prompt 72 (`2026-12-09 22:43:17 -05:00`)
> Can you make a branch called ray and run that experiment?

### Prompt 73 (`2026-12-09 22:43:28 -05:00`)
> In a new work tree make a branch called ray and run that experiment?

### Prompt 74 (`2026-12-10 07:30:36 -05:00`)
> What were the results? Did any of the take aways from the paper apply here? 

### Prompt 75 (`2026-12-10 07:32:51 -05:00`)
> can you look at the dispatcher experiment? Do you think those results are stronger to present?

### Prompt 76 (`2026-12-10 07:42:39 -05:00`)
> # Files pasted by the user:
>
> ## "How would I replace the vLLM section with these results and to set the stage? R…": /home/aengus/.codex/attachments/74a3cf99-86ef-4521-9f63-38630b02500f/Pasted text.txt
>
> Pasted text contains the user's request.
>
> ## My request:

*(Pasted text omitted: draft outline for replacing the vLLM future-work section with the multicore prototype results.)*

### Prompt 77 (`2026-12-10 07:54:55 -05:00`)
> Should I remove section 8 and move it under section 6?
> \subsection{Held-out test of selective work reporting}\label{sec:trigger}\
> To test whether reporting only on large predicted-work discrepancies improves on periodic reconstruction, we evaluate the exploratory \emph{Work-error trigger} under lognormal service ($C^2=16$, $\lambda=0.9$, exponential prediction noise). Targeting $0.25$ messages per job, we calibrate a trigger threshold of $0.5$ service-time units on five pilot seeds and hold it fixed on ten held-out test seeds (seeds 6--15).\
> \
> \begin{table}[htbp]\centering\small\
> \caption{Held-out work-error trigger vs.\ periodic work under lognormal service ($C^2=16$, $\lambda=0.9$) and exponential prediction noise.}\
> \label{tab:trigger-comparison}\
> \begin{tabular}{lrrr}\
> \toprule\
> Policy & Messages/job & Mean & p99\\\\\midrule\
> Work-error trigger & 0.221 & $5.74\pm0.28$ & $72.00\pm4.10$\\\\\
> Periodic work & 0.250 & $4.90\pm0.15$ & $33.69\pm0.79$\\\\\
> \bottomrule\end{tabular}\end{table}\
> \
> Even at a comparable communication rate ($0.221$ vs.\ $0.250$ messages per job), the trigger performs worse on both mean ($5.74$ vs.\ $4.90$) and p99 ($72.00$ vs.\ $33.69$) response time (Table\~\ref{tab:trigger-comparison}). Because the trigger is checked only at actual completions, it still cannot warn the dispatcher while a worker is stalled on a long running job---producing tail latency nearly identical to rebuilding at every completion (full baseline numbers appear in Table\~\ref{tab:heldout} of Appendix\~\ref{sec:diagnostic-details}).

### Prompt 78 (`2026-12-10 08:05:33 -05:00`)
> # Files pasted by the user:
>
> ## "ThreadSanitizer (-fsanitize=thread) passed with zero data races across the wait…": /home/aengus/.codex/attachments/fba12e6d-e176-46ce-8cc3-3bbde5e01a06/Pasted text.txt
>
> ## My request:
> Can you look at the new results? 

*(Pasted text omitted: summary of ThreadSanitizer verification and the 329-run hardware benchmark results.)*

### Prompt 79 (`2026-12-10 08:12:04 -05:00`)
> Can you fix the two remaining issues, rerun the affected benchmarks, and replace the vLLM section with these prototype results

### Prompt 80 (`2026-12-10 08:31:40 -05:00`)
> Is this committed and pushed?

### Prompt 81 (`2026-12-10 08:33:25 -05:00`)
> What is the diff between my tex files in c03b450 and prototype_results.tex

### Prompt 82 (`2026-12-10 16:23:47 -05:00`)
> Can I not just drop in your new section in place of section 9 in:
> /Users/aengusmcguinness/224/cs2242-load-balancing-message-budget/docs/report.tex\

### Prompt 83 (`2026-12-10 16:25:17 -05:00`)
> Where is that pdf? 

### Prompt 84 (`2026-12-10 16:31:28 -05:00`)
> Can you do a read over the final report? This is for a CS2242 graduate class in Probabilistic Algorithms. It should be 12-16 pages minus the appendix. Does it read well? Is the important information highlighted or buried in the appendicies? Is the application good? Anything redundant or hard to read?

### Prompt 85 (`2026-12-10 16:35:27 -05:00`)
> Can you fix this for me:
>
> - Page 13 contains **“Figure ??”**.
> - Figure 3 floats onto a mostly empty page **after the conclusion**. Move it into the prototype discussion and enlarge its labels.
> - Section 9 names Shinjuku and Perséphone without introducing or citing them; the bibliography still contains the unused vLLM references.
>
>
>
> commit, but do not push, I want to review in my emacs on my macbook

---

## Conversation 3: Find current status and report (2)
- **Conversation ID:** `01a251f5-8976-7b20-a6b5-299139dcb1af`
- **Created:** `2026-12-07 14:23:02 -05:00` (`2026-12-07T19:23:02Z`)

### Prompt 1 (`2026-12-07 14:23:02 -05:00`)
> What was the issue with replicating figure 4?

### Prompt 2 (`2026-12-07 14:24:09 -05:00`)
> What figure is presented in my paper?

### Prompt 3 (`2026-12-07 14:24:37 -05:00`)
> Can you update Figure 4 to use the corrected distinct-worker sampling results?

### Prompt 4 (`2026-12-07 15:11:35 -05:00`)
> What should I read to really understand my results and plots?

### Prompt 5 (`2026-12-07 15:34:07 -05:00`)
> Can you do an inventory of the report and see if any key terms or technical language used is entirely made up, or grounded in the literation? I am slightly confused by phrases such as `reports triggered by completions or estimation error`

### Prompt 6 (`2026-12-07 15:37:42 -05:00`)
> Can you clean up the paper a bit. Here is some feedback:
>
> ### **What Might Trip Up an Undergrad CS Senior**
>
> #### **1. Internal project history & repo artifacts leak into the main narrative**
>
> A reader who hasn't seen your earlier drafts, proposal, or codebase will hit several unexplained references:
>
> - **Forward references to "Figure 4"**: You mention "the Figure 4 audit" and "Mitzenmacher's Figure 4" on p. 2 and p. 4 before explaining what Figure 4 even is (which isn't introduced until Appendix B on p. 17). A brief phrase like *"a published comparison figure from Mitzenmacher [1] (see Appendix B)"* on first mention fixes this.
> - **"The proposal" (Section 9, p. 14)**: Sentences like *"The proposal's policy comparisons... are implemented"* and *"The final report also withdraws the proposal's unsupported novelty claims"* feel abrupt to an outside reader. If this is required for grading, consider isolating it in a short "Scope and proposal accounting" paragraph or appendix.
> - **Code/CSV archaeology in prose**: Mentioning *"older diagnostic plots and saved data abbreviate them as `alpha` and `exp`"* (p. 5), `ll_total` / `ll_updated` / `ll_none` (p. 7), *"older CSVs retain their original diagnostic columns"* (p. 13), or exact row counts like *"7,174 configuration labels"* / *"59 040 individual-run records"* reads like internal lab notes. Meanwhile, **Figure 3 (p. 15)** uses `alpha prediction noise`, `exp prediction noise`, `ll_total`, and `ll_updated` directly in its titles/legend without defining them in the caption—meaning a reader who skipped or forgot p. 5 and p. 7 has to hunt backward.
>
> #### **2. Too many policies to hold in working memory**
>
> Between Section 1.3 and Section 3 (pp. 3–7), you introduce \~15+ policies and variants (Random, Round robin, Fresh/Stale two-choice, Record insert full-scan vs. RI-2, Age-corrected record insert, Time-based, Always-go-left, JIQ, JIQ + record insert, Rate-limited pull, Periodic/Completion/No-report work, Work-error trigger, Completion-count, MSR-DT, MSR-ET, LSQ-Sample(`d`)).
>
> - A senior can follow each paragraph on its own, but by Table 2 (p. 8) or Figure 1 (p. 10), it's hard to remember what separates e.g. `Every K=2 completions` from `MSR-ET, K=3` or `Pull` from `JIQ`.
> - **Easy fix:** Add a compact **Policy Summary Table** at the start or end of Section 3 (columns: *Policy*, *What dispatcher stores*, *When worker sends a message*, *Message cost*).
>
> #### **3. A few surprising results lack 1-sentence intuition**
>
> You state the numbers very cleanly, but an undergrad who doesn't already have intuition for queueing systems may wonder *why* some results happen:
>
> - **Why does JIQ (\~1 msg/job) beat Fresh two-choice (4 msg/job) in Table 2 (p. 8)?** A one-line explanation (*"Because idle workers advertise themselves proactively, JIQ almost always routes directly to an empty queue without wasting probes on busy workers"*) makes the result click immediately.
> - **Why does staggering reports double delay from 3.06 to 6.07 (Section 8.1 / Table 8, pp. 11–12)?** You give the intuition later in Section 9 (*"comparing estimates of different ages can mislead routing"*), but putting a 1-sentence explanation right below Table 8 (e.g., how un-decayed stale counts and freshly reset counts create systematic bias toward workers whose reports are just the right age) helps a lot.
> - **What does "growing or inconclusive cases" mean in the Abstract and Section 1.2?** Until p. 8 (and Appendix A), a reader doesn't know *what* is growing. Changing the Abstract phrasing slightly to *"exclude runs whose queue lengths keep growing or fail to settle within the simulation cap"* makes it self-explanatory on page 1.
>
> #### **4. Minor statistical terminology gaps**
>
> - **"Seed half-width"** (Table 2 caption on p. 8, Appendix A on p. 16, Table 15 on p. 17) isn't standard undergrad stats terminology—defining it once in Section 4 as *"half the width of the 95% confidence interval across the 10 random seeds"* removes any guesswork.
> - **Pareto frontier / "empirically dominated" (p. 4)** and **Candidate-pool regret (p. 5 & p. 13)**: Both are defined cleanly, though on p. 13 it helps to remind the reader that `JIQ` gets `0.00` candidate-pool regret *by construction* (when idle tokens exist, all candidates have work 0; when falling back to 1 random worker, the pool has size 1).
>
> ---
>
> ### **Bonus Visual Catch in Figure 2 (Page 11)**
>
> In the legend of **Figure 2** (top-right panel, `Lognormal, exponential noise`), the `\lambda` symbol is missing—it renders as:
>
> > `N=32, =0.7`, `N=32, =0.9`, `N=32, =0.95`, `N=100, =0.7`, `N=100, =0.9`, `N=100, =0.95`
>
> Looks like Matplotlib dropped the `λ` glyph in that font (whereas `$\lambda$` or a font with Greek support would render it). Also, in **Figure 1 (p. 10)**, noting in the caption that non-tunable policies (`JIQ`, `Fresh two-choice`, `LSQ-Sample(2)`) appear as single points rather than curves would make that plot easier to scan at a glance.

---

## Conversation 4: Find current status and report (3)
- **Conversation ID:** `01a251fa-be35-7a60-b8bf-52e8b65bb7b5`
- **Created:** `2026-12-07 14:28:43 -05:00` (`2026-12-07T19:28:43Z`)

### Prompt 1 (`2026-12-07 14:28:43 -05:00`)
> Draw these distibrutions

### Prompt 2 (`2026-12-07 14:56:31 -05:00`)
> Explain `JIQ` JIQ stores idle-worker tokens, uses a known idle worker when possible, and otherwise falls back
>
> to uniform routing. The combined policy instead falls back to record insert. In the rate-limited
>
> pull protocol [5], every idle worker sends Poisson reminders at rate µ, including when its token is
>
> already stored or memory is full. Duplicate and overflow transmissions are charged before being
>
> discarded. The experiment tests token capacities c = 1 and c = N. A historical variant that
>
> suppresses reminders after advertising idleness is separately labeled and does not substitute for this
>
> protocol

### Prompt 3 (`2026-12-07 14:58:03 -05:00`)
> Is that the language used in the paper

### Prompt 4 (`2026-12-07 15:07:33 -05:00`)
> Should I use we in this paper even though I am a solo author? What are the style guides for: STOC, FOCS, and SODA

---

## Conversation 5: Review report redundancy and claims
- **Conversation ID:** `01a2600a-20dd-7c50-9f5c-b5abe3160057`
- **Created:** `2026-12-10 08:00:06 -05:00` (`2026-12-10T13:00:06Z`)

### Prompt 1 (`2026-12-10 08:00:06 -05:00`)
> How redundant is the final report? Where do I repeat myself? How can I fix the discussions and limitations? Should any of the work come out of the appendix? It seems like I make very few claims

---

## Conversation 6: Export final project prompts
- **Conversation ID:** `01a261e5-17c5-7d23-8449-1bf28a16eef7`
- **Created:** `2026-12-10 16:38:54 -05:00` (`2026-12-10T21:38:54Z`)

### Prompt 1 (`2026-12-10 16:38:54 -05:00`)
> For this final project, how can I get a high-level summary of all of the prompts used? or export them?

### Prompt 2 (`2026-12-10 16:39:33 -05:00`)
> Export all my prompts for this final project into `docs/prompts.md`

---
