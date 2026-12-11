# Load balancing on a message budget

CS2242 final project by Aengus McGuinness.

**Start with [the final paper](report.pdf).** Its editable source is
[docs/report.tex](report.tex), which includes `final_results.tex`,
`prototype_results.tex`, and `report_appendix.tex`.

## Submission contents

- `src/`: the C++20 simulators, independent time-based reference, and observers.
- `scripts/`: experiment drivers, analysis, figure generation, and PDF build.
- `tests/`: simulation invariants, saved-data audits, and report checks.
- `results/full/final_reviewed/`: duration-eligible summaries and the 150-setting
  [budget atlas](../results/full/final_reviewed/budget_atlas.pdf).
- `results/full/final_convergence/` and `pull_convergence/`: the duration audit's
  per-seed results, summaries, and stopping decisions.
- `dispatchers/`: the multicore prototype, corrected 329-run measurements,
  source hashes, hardware description, and concurrency validation logs.
- Project prompt documentation:
  [key prompts and results](prompts/key_prompts_and_results.md),
  [Codex log](prompts/codex.md), and
  [Gemini/Antigravity log](prompts/gemini.md).
- [Submission inventory](submission_inventory.md): retained evidence and
  the historical outputs removed from this checkout.

## Build the paper

Run all commands below from the repository root. Python 3 and a LaTeX installation with `pdflatex`, Latin Modern, AMS fonts,
geometry, microtype, booktabs, graphicx, flafter, placeins, and hyperref are needed.
On macOS, ensure `/Library/TeX/texbin` is on `PATH`.

```sh
python3 scripts/build_report.py
```

This compiles the saved paper in three passes and rejects unresolved references
and overfull boxes. The included TeX files contain editorial changes; compiling
is separate from regenerating analysis.

## Check the submitted results without rerunning experiments

Python analysis requires NumPy, SciPy, and Matplotlib.

```sh
python3 tests/validate_results.py results/full/final_convergence results/full/pull_published results/full/pull_convergence
python3 tests/validate_convergence.py
python3 tests/validate_final_artifacts.py
python3 tests/validate_fig4_audit.py
python3 tests/validate_final_policy_scope.py
python3 tests/validate_report_layout.py
make -C dispatchers test
```

The duration audit covers 7,174 configuration labels: 6,942 pass, 207 show
repeated finite-window growth, and 25 remain inconclusive. Count-only runs
reused under different prediction labels are not independent additional trials.
The final frontier excludes nonpassing configurations, exact-size work oracles,
and the earlier `lsq_sample` and suppressed-reminder `pull` variants. Those
variants remain in source data because the complete audit accounts for them.

## Regenerate analysis and figures

```sh
python3 scripts/review_duration_results.py
python3 scripts/frontier.py results/full/final_reviewed/{heavy_full_grid,heavy_sparse_all,exponential_all,sparse_all,lsq_faithful,variants,ties_large,fig4_exact,pull_by_prediction}/summary.csv --output results/full/frontier_final.csv
python3 scripts/summarize_diagnostics.py
python3 scripts/plot_reviewed_grid.py
python3 scripts/build_final_results.py
```

`build_final_results.py` updates analysis CSVs and simulator figures while
preserving the edited report sections. To export the complete machine-generated
table record separately, add `--raw-tex /tmp/cs2242-all-tables.tex`.
The prototype's saved data and regeneration commands are documented in
[dispatchers/README.md](../dispatchers/README.md). Re-running a hardware benchmark
produces new measurements; it is not necessary to build the submitted PDF.

## Reproduce experiments

Full-duration simulation sweeps are substantial. The saved manifests, seed data,
and source summaries are retained so the results can be checked directly.

```sh
c++ -std=c++20 -O3 src/sim_full.cpp -o /tmp/cs2242-sim
python3 scripts/run_full.py --help
python3 scripts/final_convergence.py --help
python3 scripts/run_multi.py --help
python3 scripts/calibrate_trigger.py --help
```

Use a fresh output directory for new sweeps. `run_full.py --resume` requires an
identical manifest and simulator. Reused caches must have identical simulator
semantics. The original source suites retained for the complete duration audit
are `heavy_full_grid`, `heavy_sparse_all`, `exponential_all`, `sparse_all`,
`lsq_faithful`, `variants`, `ties_large`, and `fig4_exact`; published pull is
separate. `growth_followup` supplies reusable extended-run data.

The primary model has identical FIFO workers, Poisson arrivals of total rate
`N * lambda`, immediate report delivery, and free dispatcher bookkeeping.
Each report, probe request, and probe reply costs one message. Fresh two-choice
therefore costs four messages per job. For periodic reports the nominal cost
is `1 / (lambda * T)`; comparisons use actual measured counts. Published
`pull_rcpb` and `pull_rcpb_c1` charge continuing idle reminders, duplicates, and
overflow. Faithful `lsq_sample_d` costs `2*d` messages per job.

See [diagnostic definitions](diagnostic_definitions.md),
[protocol fidelity](protocol_fidelity.md), and the
[replication audit](figure4_audit.md) for measurement details. The
approximately 3.5% time-based replication discrepancy remains unresolved;
passing finite duration checks does not prove asymptotic stability.

The [original proposal](proposal.tex),
[proposal assessment](proposal_fidelity.md), and
[literature review](literature_and_novelty.md) retain the project's scope
and attribution. Older preliminary outputs can be recovered from Git commit
`1e4e52f89af95b39657c9a1a39302397b594b176`.
