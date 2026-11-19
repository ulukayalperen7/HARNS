# Statistical evaluation primitives

`analytics.statistics.wilson_interval(successes, total)` returns the observed proportion
and fixed two-sided approximate 95% Wilson score bounds. Zero observations retain null
estimates with insufficient_sample. Exact integer counts exclude bool and require
0 <= successes <= total. The declared z value is 1.959963984540054.
[NIST formula](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).

`holm_adjust({hypothesis_id: Decimal_p})` applies Holm step-down to the explicitly
supplied hypothesis family. Values must be finite probabilities in [0,1]; IDs are
unique, trimmed and nonempty. Ties are deterministic; the result is ordered by ID.
[Official R method](https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html)
and [reference recurrence](https://svn.r-project.org/R/trunk/src/library/stats/R/p.adjust.R).

Wilson isolates the full Decimal context at precision28/HALF_EVEN. Holm integer products
use exact coefficient arithmetic, preserve singleton inputs and do not round a supplied
probability down across a decision threshold. These
primitives do not create p-values, choose a family, establish independent trials or
certify significance. Overlapping/selected market events are not automatically independent
Bernoulli draws. Scenario-specific assumptions, resampling/regime protocols and report
integration remain separate work. No strong financial label follows from an interval.

The [technical event catalogue](TECHNICAL_EVENTS.md#outcomes-and-samples) integrates nominal
Wilson references, explicit sample split/censoring and a nonoverlapping-window sensitivity
with counts and mean effects. Neither its full nor reduced sample is certified independent.
It generates no p-values or significance/stability claims. Other scenario statistics and
dependence-aware/regime evaluation remain implementation work.

Optional chronological catch-up evaluation reports nominal Wilson references separately
for positive relative return and full gap closure in each period, using completed selected
events only. IS outcomes cannot cross the split; OOS selection restarts with historical
warmup. Selected/common-peer events remain potentially dependent; no stability, significance
or untouched-holdout certification follows. Zero completed samples retain null intervals.
