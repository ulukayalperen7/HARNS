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

The [technical event catalogue](../events/technical-events.md#outcomes-and-samples) integrates nominal
Wilson references, explicit sample split/censoring and a nonoverlapping-window sensitivity
with counts and mean effects. Neither its full nor reduced sample is certified independent.
It generates no p-values or significance/stability claims. The XU100 breakdown below
keeps separate counts for each observed market condition.

Optional chronological catch-up evaluation reports nominal Wilson references separately
for positive relative return and full gap closure in each period, using completed selected
events only. IS outcomes cannot cross the split; OOS selection restarts with historical
warmup. Selected/common-peer events remain potentially dependent; no stability, significance
or untouched-holdout certification follows. Zero completed samples retain null intervals.

## Disclosure-window overlap sensitivity

`inspect-disclosure-reaction --run-id UUID --overlap-sensitivity` adds a
descriptive diagnostic to the verified price-reaction view. Each horizon compares
the original complete outcomes with a reduced sample. In the reduced sample the
earliest anchor is retained first, ties use disclosure ID, and the next anchor must
come strictly after the last retained window's endpoint. The report lists retained
and overlap-excluded IDs. Missing and incomplete outcomes remain in the full sample's
exclusion counts. The original report and assessment stay pinned. The reduced
sample is descriptive and does not establish independence or causality.
The retained TUPRS run has 11 completed windows at each of 1, 5 and 20
sessions. The reduced sample retains all 11 at each horizon.

## Course scenario sensitivity

Run the offline experiment on a pinned financial run:

```sh
python experiments/strategy-evaluation/evaluate.py WORKSPACE weekday RUN_UUID --cutoff 2026-09-10 --descriptive
```

Use the scenario kind and exact source cutoff. Disclosure and FX require an aware instant.
Omitting `--descriptive` selects strict mode. Every source must reproduce before evaluation.
The output carries its run and report digest. The experiment omits one represented calendar
quarter of completed observations at a time. Groups use detection/anchor dates for events and
return end dates for FX. This tests sensitivity to the concentration of observations in
time. Overlapping windows can share returns across quarters. The ranges describe the
inspected records and carry no confidence level or hypothesis-test interpretation.

On the five retained question pairs through 10 September 2026, all five strict results
withheld measurements. The descriptive calculations produced:

| Question | Observed sensitivity |
|---|---|
| Retail catch-up | The mean 5-session MAVI relative return changed sign across the ten deletions, ranging from −0.5281% to +0.0927% (16 complete events). The 20-session mean stayed positive across the same deletions. |
| THYAO weekday | IS full-pattern frequency ranged from 20% to 33.3% across deletions (5/18 overall). Each OOS deletion left zero matches out of two completed weeks, with 0/3 overall. |
| ASELS technical | Positive fifth-session endpoints after lower-band touches ranged from 68.75% to 75% across eight deletions (24/34 overall). |
| TUPRS disclosure | Across 11 deletions, mean benchmark-relative returns changed sign at one and five sessions. At 20 sessions they ranged from +0.4721% to +5.0277%. |
| EREGL FX | The 660-pair Pearson coefficient was −0.1471. Omitting each of 11 quarters produced coefficients between −0.1734 and −0.0283. Original pairing, minimum pair count and zero-variance checks apply. |

The private run selection and canonical results are retained under
`t12/evaluation/` in the workspace. Each entry in `selection.json` pins a kind, run UUID,
mode and cutoff. Results use decimal strings. The [stock-condition
experiment](market-regimes.md#equity-activity-and-price-direction) uses the same runner.

## Weekday and technical outcomes by XU100 regime

Add `--index-snapshot 3fcdb06d-436e-4c3e-8e86-aa8f9136e038` to the experiment
command for a weekday or technical-events source. The runner reproduces the study
and checks the index snapshot against the BIST calendar, price semantics and source
eligibility. The [market conditions](market-regimes.md) use 20 prior session returns,
a ±5% trend band and a 30% annualized volatility threshold. The index window ends
before the event's detection session. Trend and volatility are separate breakdowns
of the same events. Missing index history has its own bucket. An absent bucket
means zero selected events.

The output reports selected and complete counts, successes, success rate and
the mean and median of completed returns within each period. Weekday success requires
both Thursday and Friday to rise. Its return is the gross Wednesday-to-Friday close
change. Technical success requires a positive direction-adjusted endpoint at the
declared horizon. An in-sample technical endpoint crossing the split is incomplete.
The original study retains its interim-bounce measurement separately.

Both studies were executed for THYAO (airlines) and ASELS (technology/defense)
through 10 September 2026, with 1 January 2026 as the chronological split.
Counts below are successes / completed events. The technical rows select the
fifth-session endpoint following a lower Bollinger touch.

| Study and period | Rising | Falling | Range | Trend unknown | High volatility | Normal volatility | Volatility unknown |
|---|---:|---:|---:|---:|---:|---:|---:|
| THYAO weekday, research | 1/5 | 0/3 | 4/9 | 0/1 | — | 5/17 | 0/1 |
| THYAO weekday, OOS | 0/2 | — | 0/1 | — | — | 0/3 | — |
| ASELS weekday, research | — | — | 3/4 | — | — | 3/4 | — |
| ASELS weekday, OOS | 1/2 | — | 0/2 | — | — | 1/4 | — |
| ASELS technical, research | 2/3 | 7/8 | 11/17 | — | — | 20/28 | — |
| ASELS technical, OOS | — | 0/1 | 4/5 | — | 2/3 | 2/3 | — |
| THYAO technical, research | 1/1 | 6/11 | 22/34 | 1/1 | 2/3 | 27/43 | 1/1 |
| THYAO technical, OOS | — | 3/4 | 4/8 | — | — | 7/12 | — |

Neither weekday stock recorded a selected high-volatility week. ASELS technical
OOS had only three completed outcomes per volatility group. These samples cannot
establish performance stability. The strict primary runs withheld all measurements
under the historical-eligibility gate.

The private `t12/evaluation/` directory contains the four primary and two secondary
regime outputs. The primary run IDs are in `selection.json`. For the second stock
in each study, the corresponding `secondary-*-run.json` records the CLI parameters,
source snapshots and new run IDs from the isolated `regime-workspace`.
