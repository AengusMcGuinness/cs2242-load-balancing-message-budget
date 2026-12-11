# Submission inventory

The final paper is `docs/report.pdf`. Its five PDF figures and every result
needed for its tables and audit are retained.

## Retained evidence

- All original source suites counted by the 7,174-label duration audit, including
  legacy variants within their CSVs; these rows must not be filtered or deleted.
- Duration outcomes, extended per-seed results, reviewed summaries, final
  frontiers, and the 150-setting atlas.
- Published-pull measurements, the held-out calibration result and longer-run
  checks, multiple-dispatcher checks, and the mean-field comparison.
- Both manuscript extraction data and the distinct-worker audit, independent
  raster readings, service-clock reference, and the full replication notes.
- Corrected multicore implementation, raw runs, paired comparisons, manifests,
  hardware metadata, source hashes, and saved sanitizer log.
- The proposal, attribution/protocol notes, diagnostic definitions, and prompt
  history exports.

## Removed 336 tracked files (37.64 MiB).

These outputs are superseded and are not dependencies of the final report or
its saved-data checks. They remain recoverable from commit
`1e4e52f89af95b39657c9a1a39302397b594b176`.

- `dispatchers/results/history/pre-probe-fix`
- `results/full/heavy_all`
- `results/full/doubled`
- `results/full/proposal_gaps`
- `results/figure4_exact_duration`
- `results/summary.csv`
- `results/seed_results.csv`
- `results/message_budget.png`
- `results/figure4_partial.png`
- `results/full/frontier_exponential.csv`
- `results/full/frontier_heavy.csv`
- `results/full/frontier_heavy_full_grid.csv`
- `results/full/horizon_doubling.csv`
- `results/full/convergence_lognormal16_ll.csv`
- `results/full/convergence_random95.csv`
- `docs/gap_results.tex`
- `docs/extended_findings.md`
- `docs/research_plan.md`
- `scripts/report_figures.py`
- `scripts/summarize_gaps.py`
- `docs/figures/heavy_bounded_pareto_scv16_exp.pdf`
- `docs/figures/heavy_bounded_pareto_scv16_alpha.pdf`
- `docs/figures/fig4_numerical.pdf`
- `docs/figures/heavy_lognormal_scv16_alpha.pdf`
- `docs/figures/heavy_lognormal_scv16_exp.pdf`
- `docs/figures/heavy_full_grid_ratios.pdf`
- `docs/figures/exp_n32_l0.95.pdf`
- `docs/figures/ties_large.pdf`
- `docs/figures/exp_n100_l0.9.pdf`

- `results/full/exponential_all/plots`
- `results/full/fig4_exact/plots`
- `results/full/heavy_full_grid/plots`
- `results/full/heavy_sparse_all/plots`
- `results/full/lsq_faithful/plots`
- `results/full/sparse_all/plots`
- `results/full/ties_large/plots`

Removed 142 tracked files (11.72 MiB).

The initial-suite per-case plot directories were also removed; they precede the
final duration review and are replaced by the retained final budget atlas.
Raw seed data, summaries, and manifests in those suites remain.

The old plotting and proposal-gap summarization scripts were retired with
their outputs. The original simulator and its regression tests remain.
The report sections are edited TeX sources; analysis regeneration preserves
them. No retained measurement or audit row was changed by this cleanup.
