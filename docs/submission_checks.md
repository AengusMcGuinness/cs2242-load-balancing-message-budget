# Submission verification

Prepared from pushed main commit `1e4e52f` on December 10, 2026.

Passed checks:

- Complete coverage of 6,826 original single-dispatcher configurations and 348
  published-pull configurations; reviewed summaries match duration outcomes.
- Seed-level accounting and recomputed summaries for 74,000 extended simulator
  rows, 3,480 published-pull rows, and 4,000 extended pull rows.
- Figure-4 audit: 70 paired seed rows, censoring summaries, 117 raster fits,
  and source/data hashes.
- Frontier selection excludes legacy rules and nonpassing durations.
- All current report labels, citations, and figure references resolve; compact
  simulator tables match saved data.
- All 329 corrected prototype measurements reproduce their 47 saved summaries;
  the report's four-policy prototype table matches those summaries.
- All prototype unit tests, including queue/mailbox/probe concurrency,
  mirrored estimators, execution-time reporting, and message accounting.
- Analysis regeneration preserves the edited report TeX sources.
- Three-pass PDF build passes with no unresolved references or overfull boxes.
- No retained measurement CSV or JSON has changed.

The saved ThreadSanitizer log is retained with matching source provenance;
this preparation did not rerun the full hardware benchmark suite.
The Codex prompt export is an accessible-history snapshot. The separate
untracked Antigravity export remains on the MacBook and could not be copied
while that host was unreachable; it is not included in this package.

On the Linux preparation host, the LaTeX build used the standard CTAN
`placeins` package in a temporary TeX tree because it was absent from the host
installation. A normal MacTeX installation provides it.
