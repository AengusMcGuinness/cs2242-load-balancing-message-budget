# Figure 4 audit — 5 November 2026

The audit confirms one sampling mismatch, verifies the plotted values by an
independent extraction method, and finds no disagreement between the tested
time-based routing decisions and the published threshold rule. The remaining
time-based numerical discrepancy is **unresolved**. Passing these checks does
not establish that every possible implementation detail matches the original.

This audit uses an isolated wrapper around the production simulator: 70 new
per-seed rows at N=100, load 0.9, with total duration 50,000 and warm-up 5,000.
It tests stale two-choice at T=2,10,25 and time-based routing at T=25. Production
code, historical CSVs, the main report and the full-grid studies are unchanged.
Results and source/data hashes are in
[`results/full/fig4_audit`](../results/full/fig4_audit/).

## 1. Source and model audit

Two versions need to be distinguished:

| Source | Relevant locations | Finding |
| --- | --- | --- |
| [Author manuscript](https://www.eecs.harvard.edu/~michaelm/NEWWORK/postscripts/oldinfo-jver-submit.pdf), 28 pages | Printed pp. 4, 10, 13–15 | The existing vector extraction uses this version. The sampling footnote is on p. 4; Figure 4 is on p. 15. |
| [Final journal PDF](https://www.eecs.harvard.edu/~michaelm/postscripts/tpds2000.pdf), 15 PDF pages | Printed pp. 7, 10, 12–13 | The proposal links here. The without-replacement simulation convention is confirmed in the methods footnote on p. 10. Figure 4 is on printed p. 13 (PDF page 8), and adds a round-robin curve. |

The plots differ slightly; version choice is material to a tight numerical
comparison. Both versions describe the same time-based thresholds.

| Convention | Production Figure 4 configuration | Assessment |
| --- | --- | --- |
| N=100, load 0.9, mean-one exponential service, FIFO | Matches these parameters | Consistent with the stated model and figure labels. |
| Synchronous true-count reports every T | All worker reports are processed before the next arrival; report age restarts | Consistent with the periodic model. |
| Random tie breaking | A uniform draw chooses among minimum-score entries | Consistent. |
| Two distinct candidate servers | `Arrival.a` and `Arrival.b` are independent draws and may coincide | Confirmed mismatch to the simulation convention in both sources. |
| Record insert | Global minimum posted count, increment on assignment, reset on report | Consistent with the described rule. |
| Time-based rule | Cumulative thresholds from the report histogram; uniform selection among posted counts at most k | Matches the formula and the hand-state routing checks below. |

The 50,000/5,000 duration is explicitly stated in Section 3.4 for Figures 1 and 2.
The journal version also says those results average three simulations. Section
3.6 does not separately specify Figure 4's duration or seed count. Applying the
earlier duration to Figure 4 is a reasonable replication assumption, not an
independently verified Figure 4 execution record. The original code and numeric
run data are not in hand. The figure gives no sampling-error intervals with
which to perform a formal equality test.

## 2. Time-based thresholds: actual routing tests

For posted fractions b_i, the paper specifies

\[
t_0=0,\qquad t_k=t_{k-1}+\frac{\sum_{i<k}b_i}{\lambda}.
\]

For age in [t_k,t_(k+1)), eligible workers have posted count at most k. The
equivalent closed expression is
\(t_k=(N\lambda)^{-1}\sum_s\max(0,k-q_s)\).

At N=4 and load 1/2, two hand-worked examples are:

| Posted counts | Thresholds | Eligible worker indices |
| --- | --- | --- |
| [0,0,1,3] | t1=1, t2=2.5, t3=4 | [0,1] before 1; [0,1,2] from 1 to 4; all from 4 |
| [2,2,4,4] | t1=t2=0, t3=1, t4=2 | [0,1] immediately, despite the empty low bins; all from 2 |

[`tests/audit_fig4.cpp`](../tests/audit_fig4.cpp) constructs these states through
real assignments before a synchronous report, then probes the production
`simulate` function. It also checks permuted workers, all-empty/all-equal boards,
exact boundaries, ages immediately before/after boundaries, and phase reset.
Each snapshot/age case uses 64 deterministic routing quantiles.

**Result: all 1,728 probes across 27 cases pass.** The test exercises the actual
inline production routing branch; it does not compare two copied formulas.
The separate sampling transformation also leaves every time-based route,
response statistic and message count checked by the control test unchanged.
These are finite tests, not a proof for all states or evidence about the
original author's undisclosed code.

## 3. Sampling mismatch: paired counterfactual

[`src/fig4_audit.cpp`](../src/fig4_audit.cpp) replaces only duplicate second
candidates, using a separate random stream. Arrival times, service sizes, first
candidates and tie draws remain identical. For any alternative second worker,
the resulting conditional probability is
1/N + 1/[N(N−1)] = 1/(N−1), so this is uniform sampling without replacement.

Ten paired seeds give the following means. Intervals are 2.262 times the
standard error over seed means, or over seed differences in the last column.

| T | With replacement | Without replacement | Paired change, without minus with |
| --- | ---: | ---: | ---: |
| 2 | 3.2588 ± 0.0033 | 3.2494 ± 0.0035 | −0.0094 ± 0.0014 |
| 10 | 5.0956 ± 0.0051 | 5.1070 ± 0.0046 | +0.0114 ± 0.0047 |
| 25 | 7.9746 ± 0.0109 | 8.0129 ± 0.0084 | +0.0384 ± 0.0062 |

Approximately 0.999% of the measured arrivals originally had duplicate
candidates; none do after correction. Messages and arrival counts are unchanged.
Distinct sampling changes performance in both directions in these stale-board
experiments. It should not be assumed to improve stale routing universally.
The new with-replacement anchors use the current toolchain and agree closely
with the older archive; the paired differences use only runs generated together.

At T=25, the journal curve reads approximately 8.047, about 0.034 above the
distinct-sampling result. The manuscript curve reads approximately 8.100 by the
independent raster method, about 0.087 above it. Sampling convention and source
version therefore explain part of the earlier two-choice comparison, without
establishing exact reproduction. This correction cannot account for the
time-based gap: that policy does not use the two candidate draws.

## 4. Independent extraction and source-version check

The legacy method reads MuPDF vector stroke polygons. The audit instead uses
**Poppler rasterization at 600 dpi**, detects axis ticks from pixels, and fits
local black-pixel column centroids. It does not use the legacy stroke indices
or curve coordinates. Broad, visually selected response bands isolate curves.
Each estimate is the median of nine fits: three window widths and three black
thresholds. The spread measures method sensitivity, not statistical uncertainty
in the original simulations or a complete digitization-error bound.

All four manuscript curves were checked at T=10 and T=25. The largest absolute
raster/vector difference is **0.0096 response-time units**. Thus the earlier
roughly 0.20 time-based discrepancy is not explained by changing these two
extraction methods at the checked locations.

The final journal plot is a scanned image. A separate tick calibration gives
these approximate T=25 readings:

| Curve | Manuscript raster reading | Journal raster reading |
| --- | ---: | ---: |
| Random | 10.008 | 9.995 |
| Stale two-choice | 8.100 | 8.047 |
| Time-based | 5.835 | 5.824 |
| Record insert | 3.656 | 3.663 |
| Round robin | Absent | 5.172 |

The extra decimals permit checking arithmetic, not claims of equivalent
precision in the original plot. Line thickness, scan resolution, calibration
and unknown original run variation still matter. The earlier 0.10-unit reading
allowance was chosen by this project; it is not a confidence interval supplied
by the paper. The source-version change reduces the time-based gap only slightly.

## 5. Response measurement and existing controls

For the ten new time-based T=25 runs, the wrapper records actual routes and
independently replays FIFO departures. Replayed complete response means match
`simulate` to within 1e-8 on every audit run. It then changes only the treatment
of measured arrivals unfinished at the horizon:

| Measurement on the same routes | Mean | Paired change from complete responses |
| --- | ---: | ---: |
| Full response of every arrival after warm-up | 5.638650 ± 0.006294 | — |
| Include only those also completed by the horizon | 5.638021 | −0.000629 ± 0.000109 |
| Cap each response at the horizon | 5.637899 | −0.000751 ± 0.000089 |

On average 554.6 measured jobs are unfinished, out of roughly 4.05 million.
Neither tested right-censoring convention produces an effect remotely as large
as the journal gap of about 0.186; both move the mean slightly farther away.
Other possible original measurement conventions are not thereby ruled out.

Previously saved controls also remain informative:

| Time-based T=25 control | Mean and 95% seed half-width |
| --- | ---: |
| Archived main simulator, 50,000/5,000 | 5.6369 ± 0.0101 |
| Main simulator at doubled duration, 100,000/10,000 | 5.6446 ± 0.0071 |
| Independent renewal-service-clock engine, 50,000/5,000 | 5.6466 ± 0.0143 |

They agree within their stated intervals. The independent engine changes
service-event generation and uses a queue-area mean, but shares the same
interpretation of the paper's phase rule. It is not an independent check of
every modeling assumption. Longer runs alone have not closed the gap.

## Disposition

- **Confirmed:** the archived two-choice comparison uses a different sampling
  convention from the paper's stated simulation convention.
- **Confirmed:** the earlier extraction targets a manuscript version with a
  slightly different Figure 4; the final journal figure is now checked too.
- **Passed:** the hand-state production-routing checks, sampling isolation,
  independent FIFO replay and independent raster/vector cross-check.
- **Too small to explain the time-based discrepancy:** the tested end-of-run
  censoring effects and the measured source/extraction changes.
- **Still unresolved:** why the published time-based curve is about 3.2% above
  the new audit mean at T=25. These checks identify no threshold bug, but do
  not prove that the implementation reproduces the original simulation.

The remaining unknowns concern original execution details or an untested
interpretation/implementation difference. Original code or numeric run data
would be the most direct discriminator. The audit supplies no basis for
changing thresholds, widening tolerances, or attributing the difference to
an error in the published paper.

## Reproduce the bounded audit

Requires C++20, Python with NumPy and Pillow, and Poppler (`pdftoppm`). Download
the two primary PDFs linked above to local paths, then run:

```sh
c++ -std=c++20 -O3 -Wall -Wextra -pedantic tests/audit_fig4.cpp -o /tmp/cs224_fig4_test
/tmp/cs224_fig4_test
python3 scripts/audit_fig4_runs.py
python3 scripts/audit_fig4_raster.py --paper /path/to/oldinfo-jver-submit.pdf \
  --journal /path/to/tpds2000.pdf
python3 tests/validate_fig4_audit.py
```

The manifest records the source PDFs, compiler, dependencies and source/data
hashes for this audit snapshot. CSV hashes normalize line endings to LF. Fixed
seeds reproduce streams within a toolchain; different standard-library
implementations need not generate identical streams. All intervals here use
seeds as the independent units.
