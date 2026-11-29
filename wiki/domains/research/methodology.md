# HARNS — Research and Backtesting

A scenario measures a defined financial question. An event study selects observations
at detection time and measures subsequent outcomes. A strategy backtest additionally
simulates explicit orders, fills, costs and capital. All calculations use pinned
inputs. The source contracts determine eligibility and the harness checks any model
interpretation. [Source policy](../market-data/provenance.md) · [Harness policy](../harness/ai-policy.md)

## Minimum Research Protocol

Before the first scenario evaluation, record a versioned research specification with these rules:

| Concern | Minimum policy |
|---|---|
| Event identity/time | Record instrument, rule/version, underlying event time and actual detection/confirmation time T. Use only inputs known by T. |
| Horizon | Declare forward horizons in market trading sessions, reference price/time, benchmark and return basis before evaluating outcomes. |
| Incomplete outcomes | Keep the detected event, mark unavailable horizons incomplete and report excluded counts separately. Do not treat missing/delisted outcomes as zero or wins. |
| Overlap | Initial inferential summaries retain the earliest eligible event per instrument/rule and suppress later events until its longest declared horizon completes. Preserve all candidates and suppression counts. Exploratory all-event summaries must disclose overlap; do not claim observations across instruments/dates are independent. |
| OOS | Predeclare chronological research/validation/test boundaries. Remove training/validation events whose outcome horizon crosses the next partition. Historical warm-up inputs are allowed if known at the decision time; future outcomes are not. |
| Sample | Report detected, eligible, excluded, complete and OOS counts per horizon, plus peer coverage. Strength thresholds are scenario-specific, versioned and justified; no universal event-count cutoff. |
| Benchmark | Align currency, session/horizon and price/total-return basis. Initial peer comparison uses the median of eligible same-sector peers from the frozen map, excluding the target. Record peer IDs and exclusion reasons; no silent sector merging or synthetic peer invention. |
| Trials | Record all tested configurations, versions, periods, results and selection reasons, including failures. Once a holdout influences changes, label it as used research data rather than fresh OOS evidence. |
| Simulation engine | Pin engine/library and calculation versions, signal and fill timing, cost assumptions, and output artifacts. Check simulated fills against the declared execution rules. |
| Uncertainty | Report mean/median, dispersion, sample dependence, missingness and selection limitations. Any interval/significance method must state its assumptions; without a defensible method, restrict claims rather than invent certainty. |

For sector catch-up, measure the target's forward return minus its declared peer-median return over the same horizon; XU100 comparison is separate. A peer median is a descriptive comparator, not automatically an investable portfolio. If a simulated benchmark portfolio is used, specify weights, rebalancing and costs separately.

The [course sample-question contract](../../project/course/question-contracts.md) explicitly requests
the median of the entire selected retail group, including the target. Catch-up research
records this `selected_group` reference separately from the default `other_peers` rule;
both selection and outcome windows use the same declared reference. Strategy B retains
its frozen-peer definition. Rates from different references are not interchangeable.

A close-based signal is available only after that completed bar and any confirmation delay. Event returns from the detection close are descriptive measurements; do not present them as achievable fills. Initial daily strategy simulation uses the next eligible session open plus stated costs/slippage, subject to tradability. No same-close fill from a signal first computed after that close.

Before a position-based backtest, specify initial capital, sizing, long/short permissions, concurrent-position limits, cash handling, entry/exit timing, stop/gap handling, ambiguous intrabar ordering, suspensions/untradable bars, and end-of-period liquidation policy. Unknown intrabar sequence uses a declared conservative rule or exclusion, not whichever ordering improves returns.

All decisions obey [point-in-time visibility](../market-data/provenance.md#15-time-semantics). Outcome columns remain confined to evaluation and cannot enter event filters, feature construction or agent selection at T.

## 5. Mandatory Course Scenarios

The course [question contracts](../../project/course/question-contracts.md) specify
the sector catch-up, weekday, technical reversal and quarterly disclosure questions.
Their source coverage and observed results belong to the
[deterministic rehearsal](../../project/course/deterministic-acceptance.md).

### Implemented weekday calculation core

`analytics/weekday.py` supplies a pure, single-series fixed-pattern event study.
`WeekdayConfig` pins inclusive start/as-of, an OOS split and an explicit per-side cost
assumption in basis points. Inputs are validated close prices and a sorted, unique,
independent scheduled-session grid, including Monday-return warm-up. The core cannot
certify that a caller-supplied schedule is complete; production composition must use the
reviewed market calendar and enforce snapshot/source gates.

Daily returns are close-to-previous-scheduled-close. Select only strictly negative
Mon/Tue/Wed returns; keep every selected Thu/Fri outcome, including losses. Report
full-pattern matches (both Thu and Fri positive) separately from positive combined
Friday/Wednesday return. Compare with all eligible weeks regardless of the condition.
Summaries separate IS/OOS and include counts, mean/median, incomplete outcomes and dated
exclusions. Partial-start, holiday, split-crossing and invalid condition weeks are
excluded. Missing scheduled prices never shorten a window. Final-week selected events
remain incomplete when Friday exceeds the cutoff; later prices are ignored.

Cost sensitivity uses `(1 + gross) * (1 - c) / (1 + c) - 1`, with `c = bps / 10000`
per side. It is a hypothetical Wednesday-close/Friday-close comparison, not an achievable
fill from a signal first known after Wednesday close or a complete trading backtest.
No significance or stability conclusion is generated. No new dependencies or LLM calls
are used. `application/weekday_research.py` adds pinned-snapshot quality gates, immutable
report/run publication and existing replay through the `weekday` CLI; see
[stored weekday operations](commands.md#stored-weekday-research).
The [weekday study](events/weekday-analysis.md) exposes the controlled workflow.
[Statistical evaluation](evaluation/statistics.md) documents the course comparison and its limits.

### Implemented lower-band technical pilot

`analytics/indicators.py` implements pure daily indicator calculation over `PriceBar`
inputs and an independent sorted unique scheduled-session grid. `analytics/reversal.py`
measures lower-Bollinger touches and two combined cohorts. These functions perform no
network/storage/model calls. Inputs must represent one instrument with compatible
OHLC/volume semantics. No strict historical eligibility is granted by calculation.

The declared pilot conventions are:

| Indicator | Default and exact convention |
|---|---|
| Bollinger | 20 close SMA, population variance (divisor N), ±2 standard deviations; current completed close included |
| RSI | 14 close changes; seed mean gain/loss, then Wilder smoothing; `100*gain/(gain+loss)`, both zero =>50 |
| ATR | 10 true ranges; first bar uses high-low, seed mean then Wilder smoothing |
| Supertrend | ATR multiplier3; bearish initialization at first valid ATR; prior-close/final-band updates and strict band-break direction changes; warm-up direction None |
| Relative volume | Current volume / preceding 20 scheduled volumes' mean, excluding current; unknown input or zero baseline =>None |
| RSI trough | Strict local minimum at t-1 using t-2,t-1,t; recorded only on confirmation t with separate pivot date |
| Ichimoku | High/low midpoints 9/26/52; displayed spans at t use values computed at t-26; no future close/backshifted feature |

The calculation uses a fixed 28-digit Decimal context. Missing scheduled OHLC resets
all histories/state; it never becomes a skipped date or interpolated price. Missing
volume affects volume confirmation, not valid price indicators. Unavailable values
remain None until the required continuous history exists. Parameters/seeds are declared
HARNS conventions, not optimized settings or a guarantee of chart-platform parity.

Formula-family references: TradingView's [Bollinger](https://www.tradingview.com/support/solutions/43000501840-bollinger-bands-bb/),
[RSI](https://www.tradingview.com/support/solutions/43000502338-relative-strength-index-rsi/),
[ATR](https://www.tradingview.com/support/solutions/43000501823-average-true-range-atr/),
[Supertrend](https://www.tradingview.com/support/solutions/43000634738-supertrend/) and
[Ichimoku](https://www.tradingview.com/support/solutions/43000589152-ichimoku-cloud/) documentation.
HARNS does not copy indicator-library code or introduce a numerical TA dependency for
this bounded, hand-tested Decimal implementation.

A touch is `low <= current lower band`, recognized after bar close. Keep every touch,
including consecutive touches. Three cohorts share the same touch-day close anchor:

- all lower-band touches;
- touch plus a prior-day RSI trough **newly confirmed today** and current relative
  volume >=1.5; a touch on the pivot day is never retrospectively relabeled;
- touch plus bearish Supertrend and close below both displayed cloud spans.

Unknown cohort inputs are None, distinct from false; summaries report those counts.
Returns at 1/3/5/10 scheduled sessions are endpoint close ratios minus one, not the
maximum rise within the window. Missing intermediate OHLC or an incomplete horizon
produces a retained unavailable outcome, excluded from mean/median and success counts.
Strictly positive endpoint return is a success; zero/negative is a failure. Report
completed/incomplete and small-sample flags (default fewer than 20 completed), not just
hit rates. Overlapping events are correlated, multiple testing remains a risk, and no
significance, stability, executable-fill or investment-advice conclusion is generated.

This core covers only the sample-question lower-band comparison. Its pinned-snapshot
workflow/CLI publishes immutable reports using the shared single-series quality policy;
see [stored technical operations](commands.md#stored-technical-reversal-research).
The [causal technical event catalogue](events/technical-events.md) additionally implements the
required Bollinger, RSI, KAMA, Supertrend, cloud and support/resistance families with
all/high-volume cohorts, explicit IS/OOS censoring, endpoint/within-window measurements
and nominal uncertainty/nonoverlap sensitivity. For exercised windows and sample limitations see the [course statistics](evaluation/statistics.md).

### Implemented source-reported margins

`analytics/fundamentals.py` calculates operating margin as
`ifrs-full_ProfitLossFromOperatingActivities / ifrs-full_Revenue` and net profit margin as
`ifrs-full_ProfitLoss / ifrs-full_Revenue`. Both are fractions over one exact consolidated
income-statement context. The denominator must be positive and finite; negative or zero
profit remains valid. Preserve exact filing/issuer/time, scope, currency, column/header,
period identity and both source facts. Duplicate or missing inputs produce unavailable
records; supported windows are calendar quarter, YTD and annual. EBITDA/leverage metrics
are unsupported, and this module does not select bank-specific metrics.

Each current margin matches exactly one previous-labelled margin from the same filing,
same scope/currency/window boundaries and exactly one year earlier. Missing or ambiguous
comparatives remain excluded. Default numeric differences block unknown accounting
comparability. Explicit descriptive differences use current minus prior margin, retain
`accounting_comparable=false` and an unverified-accounting reason, and do not classify
improvement or estimate monetary growth. Units are fraction points: .05 means 5 percentage
points, not relative growth. No cross-filing splice or YTD subtraction is performed.

This limit matters because [IAS 29](https://www.ifrs.org/issued-standards/list-of-standards/ias-29-financial-reporting-in-hyperinflationary-economies/)
expresses comparative information in the measuring unit current at the reporting period
end. Filing membership alone does not certify accounting comparability. The reported
operating-profit concept is not substituted for EBITDA; the distinction also appears in
[SEC's EBIT/EBITDA guidance](https://www.sec.gov/rules-regulations/staff-guidance/corporation-finance-interpretations/non-gaap-financial-measures#section-103).
This is a definition reference, not an assertion of U.S. reporting rules for BIST issuers.

Arithmetic pins a 28-digit HALF_EVEN context and all process-dependent settings. Overflow
or inexact underflow excludes the affected metric/difference. Normal rounding to 28
significant digits is disclosed precision, not an accounting certification. Source and
metrics JSON rendering is pinned locally in the importer. All derived values remain
historically ineligible; availability and revisions are not inferred. The import command
publishes a separate [linked artifact](../market-data/disclosure-evidence.md#derived-margins-and-period-differences).

A separate [issuer-measurement API](../market-data/issuer-metrics.md) handles source-reported EBITDA
and net-debt observations. It derives issuer-defined EBITDA margins and permits leverage
recomputation only with compatible full twelve-month EBITDA. Reported leverage ratios
stay separate, and unknown denominator/definition/source metadata is not inferred.
This does not extend the KAP margin profile or certify a full EBITDA reconciliation.

### Implemented disclosure price-reaction core

`analytics/disclosure.py` provides a pure calculator over explicit aware session closes,
source/version-identified disclosures, selected stock/benchmark/fixed peers and an aware
evaluation cutoff. The [stored workflow](commands.md#disclosure-reaction-workflow)
composes archived evidence and price snapshots. By default, publication and safe known
time must be supplied; false eligibility or unknown/future
availability produces reasons without measurements. Source/price/revision/peer-membership
verification and complete session-close coverage remain caller prerequisites.

Calculation version 2 additionally permits a separate `assumed_available_at` only with
explicit descriptive mode. Original published/known/eligibility fields remain unchanged.
Output records the actual timestamp used and whether its basis is verified known time
or assumed displayed time. Verified known time takes priority; an assumption cannot
precede a supplied source timestamp. No assumption is invented by the calculator.

The anchor is the last supplied close at or before the availability used. Horizon 1 ends at the
first close strictly after that time; horizons 5/20 count subsequent supplied sessions.
Intraday announcements use the preceding close; after-close announcements use that day's
close; exact-close equality uses that close as baseline. A missing baseline blocks the
event. No incomplete cutoff-day close or later price may enter the result. Intraday
windows include pre-release same-day movement and are not executable trading fills.

For each complete horizon, simple return is `end_close / anchor_close - 1`. Report the
stock return, benchmark return, median of the fixed peers' horizon returns, stock minus
benchmark and stock minus peer median. Every selected peer and all intermediate stock/
benchmark/peer prices must be present; missing data excludes that comparison without
silently shrinking the peer set. Prices must be positive finite Decimals. Calculations
use a fixed local 28-digit context. Incomplete horizons retain reasons and no numbers.

These horizon return differences are not summed daily CAR, fitted market-model residuals,
significance tests or causal financial-statement effects. Event-window and normal-return
model choices are distinct in [MacKinlay (1997), Event Studies in Economics and Finance](https://www.bu.edu/econ/files/2011/01/MacKinlay-1996-Event-Studies-in-Economics-and-Finance.pdf).
Overlaps/other news may confound outcomes; the peer median is not an investable portfolio.
The [quarterly release study](evaluation/quarterly-releases.md) documents which
filings support comparable changes. The [controlled disclosure workflow](commands.md#controlled-disclosure-studies)
binds retained sources and explicit time assumptions.

## 13. Strategy Contract

A reusable strategy should answer eight questions:

1. What input data does it use?
2. What signal/event does it detect?
3. Which filters must hold?
4. When does it enter?
5. Where is the initial risk boundary?
6. How is an open trade managed?
7. When does it exit?
8. How is performance measured?

The [StrategyDefinition entity](../../architecture/domain-model.md#25-strategy-definition) identifies these versioned rules. This section owns their research responsibilities; implementation schemas must not introduce competing rule names.

---

## 16. Backtest Purpose

A position-based backtest needs an executable signal, capital, costs and an aligned
benchmark. An event horizon measured from the detection close is descriptive.

### Backtest implementation

The [daily engine](backtesting/engine.md) applies close-derived signals at the next
eligible open, tracks positions and cash, and marks open holdings at the end of the
period. The [portfolio contract](backtesting/portfolio-risk.md) distinguishes
independent funded sleeves from shared-cash order admission.

Predeclare chronological partitions. Report gaps, tested parameter sets, censored
windows and overlapping events. A holdout inspected while revising a rule loses
its independence. A passive benchmark needs the same horizon and an explicit cost
and return basis. See the [metric definitions](evaluation/strategy-metrics.md),
[stability diagnostics](evaluation/strategy-stability.md) and
[regime comparison](evaluation/market-regimes.md).

## 28. Course Strategy Variants

The full course comparison uses progressively richer evidence sets (project specification §29):

```text
A — Technical Only
B — Technical + Sector Relative
C — Technical + Sector + Fundamental
D — Full Structured + Macro
E — Full Contextual + Verified News/Speech
```

Evaluate these variants using consistent backtest and quality rules; freeze each rule/configuration and preserve unsuccessful results.

These **strategy variants A–E** are not the **harness experiments A–E** defined in [AI and Harness](../harness/ai-policy.md#28-course-harness-experiments). The strategy study changes the included information/rules; the harness study changes the control/evidence workflow. Report them separately to avoid confusing the effect of a fine-tuned model, a strategy feature and a harness gate.

---

For the frozen A–E case and the parameterized strategy limits, see the
[course strategy comparison](evaluation/course-strategy-comparison.md).

## 34. Research Result

Measured research assessment uses the values owned by [DOMAIN_MODEL §37](../../architecture/domain-model.md#37-final-research-status), independent of lifecycle and human review.

For the retained course studies, blocked data can yield `ANALYSIS_UNSAFE`.
A descriptive result can yield `INVESTIGATE` with stated limitations. A
stronger candidate label requires the evidence specified for that question.
[Question contracts](../../project/course/question-contracts.md) · [Rehearsal](../../project/course/deterministic-acceptance.md)

The report records its source snapshots, calculation version, parameters, exclusions
and assessment. A stored view reads the retained report. Recalculation requires the
exact input artifacts. [Research commands](commands.md) · [Report packages](report-packages.md)

## 37. Course Examples and Their Limits

The private teaching examples illustrate calendar and event statistics. A centered
pivot is detectable only when its confirmation bar is available. Selecting weekday
events on the Thursday and Friday outcomes introduces look-ahead bias. Overlapping
full and recent windows cannot serve as independent holdouts. Verify each convention
against the named calculator before using an example in research.
[Course sources](../../project/scope.md#course-reference-alignment)
