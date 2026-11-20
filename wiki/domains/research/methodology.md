# HARNS — Research and Backtesting

**Status:** Reconciled research baseline; calculations, data coverage and backtests remain unverified

Owns scenario/strategy/evaluation research rules. Meanings come from [canonical terminology](../../architecture/domain-model.md#canonical-terminology); inputs obey [data policy](../market-data/provenance.md). [Course alignment](../../project/scope.md#course-reference-alignment) identifies the inspected sources.

## 1. Purpose

This document defines how HARNS turns financial ideas into explicit research questions, scenarios, strategies, historical tests, evidence, and conclusions.

The goal is not to search until a profitable-looking result appears.

The goal is to create reproducible financial research that can be challenged, repeated, compared, and rejected when the evidence is weak.

Research calculations remain deterministic and independent of the selected LLM or its hosting location. The group-developed course LLM may explain approved research outputs, but it cannot supply historical facts or alter the measured results; see [AI and Harness](../harness/ai-policy.md#22-course-llm-development-and-future-machine-learning).

---

## 2. Research Principle

> **Treat financial ideas as hypotheses to test, not assumed profitable rules.**

Week 3's question metaphor explains motivation. HARNS reserves Scenario for the research question and Strategy for the explicit rules under the [canonical terminology](../../architecture/domain-model.md#canonical-terminology).

HARNS should first ask:

- What behavior are we trying to detect?
- Why might it exist?
- Which data are needed?
- What would contradict the hypothesis?
- How will it be evaluated historically?
- Which market regime does it depend on?
- What is the benchmark?
- What would make the result too weak to trust?

---

## 3. Research Lifecycle

Research responsibility overview; [AI_AND_HARNESS](../harness/ai-policy.md#5-harness-state-machine) owns the actual lifecycle, optional stages and failures:

```text
Question
  |
  v
Hypothesis
  |
  v
Required Data
  |
  v
Quality Checks
  |
  v
Scenario / Strategy
  |
  v
Historical Events
  |
  v
Backtest / Event Study
  |
  v
Evidence Bundle
  |
  v
Risk + Statistical Checks
  |
  v
AI Explanation
  |
  v
Deterministic Claim Verification
  |
  v
Human Review
  |
  v
Later Outcome Evaluation
```

---

## 4. Scenario vs Strategy

Use the [authoritative definitions](../../architecture/domain-model.md#canonical-terminology).

A sector catch-up Scenario can produce descriptive evidence without an entry/exit rule. A Strategy can consume that evidence through explicit filters, entry, risk and exit behavior. Evaluate a defined event with an Event Study; evaluate an explicit strategy under stated assumptions with a Backtest.

A scenario can inform multiple strategy variants. Neither an observed pattern nor a profitable simulation automatically warrants a strong conclusion.

---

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
| Simulation engine | Pin engine/library and calculation versions, signal and fill timing, cost assumptions, and output artifacts. Changing from a simple deterministic evaluator to vectorbt must not silently change the meaning of a backtest. |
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

HARNS must implement the four required scenarios.

### Scenario 1 — Sector Relative-Value / Catch-Up

Question:

> Which stocks are lagging strong peers, and do similar laggards historically catch up?

Use the versioned [universe and peer-coverage policy](../market-data/provenance.md#8-universe). The fixed cohort includes singleton sectors and small peer groups; report insufficient peers and limited comparability rather than inventing peers or silently changing sectors. A price lag alone does not establish undervaluation.

Typical steps:

1. define sector peer groups,
2. calculate stock and sector-relative performance,
3. identify leaders and laggards,
4. define a lag threshold,
5. measure subsequent relative return,
6. evaluate hit rate and catch-up magnitude,
7. test whether technical/fundamental filters improve stability.

Potential outputs:

- lag score,
- sector strength,
- forward relative return,
- median catch-up,
- false-positive rate,
- regime stability.

---

## 6. Scenario 2 — Weekday and Multi-Day Pattern

Question:

> Are there stable weekday or multi-day return patterns?

Example:

```text
Mon-Tue-Wed down
Thu-Fri up
```

Required discipline:

- count occurrences,
- report mean and median,
- include transaction costs if converted into a trading rule,
- split in-sample and out-of-sample,
- test multiple stocks,
- test different periods/regimes,
- warn about data snooping,
- compare conditional behavior with unconditional or appropriately defined null behavior.

Distinguish retrospective full-week sequence counts from predictive research. To evaluate a Wednesday-known condition, select on Monday–Wednesday only, then measure all Thursday–Friday outcomes. Requiring Thursday/Friday to be positive in the event filter would select on the outcome.

A visible pattern may be random.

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
MCP exposure, multi-stock/regime comparisons and statistical evaluation remain
implementation work. Strict historical eligibility remains blocked.

---

## 7. Scenario 3 — Technical Reversal Event

Question:

> Under which technical conditions do reversals repeat, how often, and with what forward-return distribution?

Required course event families (project specification §§8 and 13):

- lower Bollinger touches/upward reversals, middle-band continuation/rejection, and upper-band touches/downward reversals,
- RSI local troughs/peaks; divergence candidates are optional,
- KAMA slope changes, price crosses and trend persistence,
- Supertrend flip,
- Ichimoku breakout, rejection and return into the cloud,
- support/resistance touches and subsequent reversal strength,
- volume confirmation and single-versus-combined-event comparisons.

Important principle:

> A detected event is not automatically a BUY signal.

It is a historical event that must be measured. A trough/pivot confirmed using later bars is available only at confirmation time; do not backdate detection to the visual extremum. Reversal strength is an outcome, not a contemporaneous input.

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
and nominal uncertainty/nonoverlap sensitivity. Source coverage, regime/stability
evaluation and course-wide reports remain required; this is not full Scenario3 certification.

---

## 8. Scenario 4 — Quarterly Fundamental Change and Price Reaction

Question:

> How do changes in company fundamentals relate to subsequent price performance after the information became public?

Potential features:

- revenue growth,
- EBITDA growth,
- net profit growth,
- margins,
- ROE,
- leverage,
- liquidity,
- valuation,
- Net Debt / EBITDA,
- operating cash flow and cash conversion.

Required discipline:

- use publication/known time,
- never expose future financial statements to earlier dates,
- compare subsequent returns against XU100 and sector peers,
- preserve point-in-time data,
- compare quarter-over-quarter and year-over-year facts only on compatible accounting/period bases,
- use sector-appropriate metrics rather than forcing industrial ratios onto banks.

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
Comparable financial changes, improvement-group comparisons, complete course workflow and MCP
integration remain unimplemented. The scheduled BIST calendar does not certify close
times; the imported KAP observations remain historically ineligible.

---

## 9. Technical Research Inputs

Required course indicator groups include:

- SMA,
- EMA,
- KAMA,
- RSI,
- MACD,
- Bollinger Bands,
- ATR,
- Supertrend,
- Ichimoku,
- support/resistance,
- volume/turnover.

These are features, not truths.

No indicator should be treated as a guaranteed signal.

---

## 10. Fundamental Research Inputs

Course fundamental categories, where applicable to the issuer/sector:

### Growth

- revenue growth,
- EBITDA growth,
- net profit growth.

### Profitability

- ROE,
- ROA,
- EBITDA margin,
- net profit margin.

### Leverage

- Net Debt / EBITDA,
- Debt / Equity.

### Liquidity

- Current Ratio,
- Quick Ratio.

### Cash Flow

- operating cash flow,
- cash conversion.

### Valuation

- P/E,
- P/B,
- EV/EBITDA.

The system should interpret metrics together rather than treat one ratio as decisive.

---

## 11. Macro Context

Required course macro inputs:

- USD/TRY,
- EUR/TRY,
- TCMB policy context,
- Fed policy context,
- TÜİK inflation.

Macro regime labels and additional series are optional derived context.

Macro data adds context.

It should not become an untested narrative such as:

> "USD increased, therefore this stock must fall."

Relationships should be tested.

---

## 12. News / Disclosure / Transcript Context

Context may help answer:

- What changed?
- Was there a material company event?
- Did management announce something?
- Did an expert make a relevant public claim?
- Does the narrative align with measurable data?

Rules:

- official disclosures have higher evidential status than commentary,
- commentary must remain timestamped,
- textual context does not replace numerical verification,
- source metadata must be preserved,
- extracted claims must retain their source document/video, publication time and relevant segment or passage reference,
- only context eligible under the run's `as_of` and visibility policy may influence historical analysis.

The course news/speech requirement should use a **small, real and reproducible ingestion workflow** on approved, lawfully accessible material. Do not hard-code a speaker's supposed statements as analytical inputs. Later, selected-channel monitoring may detect new videos, obtain permitted transcripts or speech-to-text, extract attributed claims and store them as `ContextItem` records. The automated subscription/monitoring service is not a prerequisite for the course research layer.

A retrieval step (including future RAG) selects relevant, source-linked context at analysis time; it does not turn commentary into verified financial facts. Any proposed link between a news/speech event and later price movement must be tested with appropriate timing, controls and uncertainty. See [context and provenance policy](../market-data/provenance.md#29-news-and-transcript-ingestion).

---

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

## 14. Market Regimes

A strategy may behave differently in different market structures.

Reference regimes:

- trending,
- sideways/range,
- high-volume/event-driven,
- reversal/exhaustion,
- high volatility,
- low liquidity.

HARNS should avoid assuming one strategy works equally across all regimes.

The [stored strategy stability diagnostic](evaluation/strategy-stability.md) reports partition-local
daily mean uncertainty and past-only same-stock buy-and-hold conditions. These descriptive
wealth conditions do not identify general market, liquidity or macro regimes.

The [explicit index-reference diagnostic](evaluation/market-regimes.md) groups reproduced daily
returns by preceding index trend and sample volatility, preserving unknown observations
and source gates. Its six descriptive groups do not certify liquidity, macro or
exhaustion conditions, nor statistical significance or a tradable filter.

Regime detection may initially be simple and rule-based.

---

## 15. Parameterization

Strategies should be configurable rather than duplicated per instrument.

Bad:

```text
ASELS strategy code
THYAO strategy code
TUPRS strategy code
```

Preferred:

```text
strategy + parameters + instrument
```

Example:

```text
strategy_id = breakout_v1
instrument_id = <stable HARNS ID for ASELS on BIST>
lookback = 20
volume_multiplier = 1.5
stop_atr = 2.0
```

---

## 16. Backtest Purpose

A backtest asks:

> If this exact historical rule had been followed using only information available at the time, what would have happened under stated assumptions?

A backtest:

- tests a hypothesis,
- can falsify a weak rule,
- can reveal instability,
- can reveal regime dependence.

A backtest does **not** guarantee future profit.

### Backtest implementation

Use small, tested deterministic calculations for event studies and descriptive forward-return statistics. For position-based strategy simulations, **vectorbt is a candidate behind HARNS's historical-evaluation interface**, conditional on the selected version's license (including any Commons Clause restriction), package compatibility and independently checked execution behavior. It is not an unconditional dependency. HARNS retains data visibility, signal definitions, cost/fill assumptions, benchmark alignment, evidence and stored results. If unsuitable, use a narrowly scoped deterministic evaluator rather than build a general-purpose portfolio engine.

Before accepting vectorbt output, verify representative trades against small hand-checkable fixtures, including next-eligible-session execution after close-based signals, fees/slippage, gaps, open positions, missing data and market-session rules. Pin the vectorbt version, configuration and output artifacts. If a needed market rule is unsupported or cannot be validated, restrict or block that simulation rather than quietly assuming correct fills. Do not equate an event study with a tradable backtest.

Strategy Backtesting remains course-critical. Later [AI Research Outcome Evaluation](../harness/ai-policy.md#20-outcome-evaluation) checks preserved assessments and explicit hypotheses; narrative quality and price-direction accuracy are not trading profitability.

---

## 17. Benchmarking

A strategy result is incomplete without comparison.

Potential benchmarks:

- buy-and-hold of the same instrument,
- XU100,
- sector benchmark,
- cash/risk-free proxy where relevant,
- future asset-specific benchmark.

Example:

```text
Strategy return: +40%
XU100: +55%
```

The strategy may have made money while still underperforming a passive benchmark.

---

## 18. Transaction Costs

Backtests should include realistic costs where a trading rule is evaluated.

Potential costs:

- commission,
- spread,
- slippage,
- exchange/market fees where relevant.

The exact cost model should be explicit and versioned. Specify whether each cost is per side or round trip, charge actual simulated entries/exits, and do not treat subtracting one arbitrary constant from a descriptive event mean as a complete trading backtest.

---

## 19. Slippage

Future execution price is not always equal to the theoretical signal price.

Slippage assumptions may depend on:

- liquidity,
- spread,
- volatility,
- trade size,
- order type.

The course MVP may use a simplified cost model, but the assumption must be documented.

---

## 20. Look-Ahead Bias

Hard rule:

> Never use information that would not have been known at the decision time.

Examples of invalid behavior:

- using tomorrow's close to generate today's signal,
- using a financial statement before its publication date,
- using future index membership,
- using later revised macro data without an explicit policy.

Look-ahead leakage should be a hard quality failure.

---

## 21. Survivorship Bias

Using today's BIST 100 membership for all historical dates may distort results.

HARNS should:

- use historical membership when available,
- preserve universe version,
- report limitations when historical constituent data are incomplete.

---

## 22. Data Snooping / Multiple Testing

Trying many combinations increases the chance of finding a result that looks profitable by luck.

Example:

```text
144 parameter combinations
```

A top-performing configuration is not automatically a genuine edge.

Controls may include:

- predefined research questions,
- train/test split,
- out-of-sample evaluation,
- walk-forward testing,
- cross-instrument validation,
- minimum event counts,
- multiple-testing warnings,
- limiting arbitrary parameter search.

---

## 23. Overfitting

Warning signs:

- highly specific parameters,
- one-stock-only success,
- strong in-sample but weak out-of-sample result,
- very small event count,
- many filters with almost no trades.

More filters do not automatically improve a strategy.

---

## 24. Minimum Sample Size

A strong-looking result from a tiny number of cases should be treated as weak evidence.

Scenario definitions should declare minimum event-count expectations.

Example:

```text
9 historical events
```

may result in:

```text
INCONCLUSIVE
or
WEAKLY_SUPPORTED
```

rather than a strong conclusion.

Exact thresholds may vary by scenario.

---

## 25. In-Sample and Out-of-Sample

Reference approach:

```text
historical data
  |
  +--> training / research period
  |
  +--> later out-of-sample period
```

The out-of-sample period should not be used to tune the original rule.

---

## 26. Walk-Forward Testing

Future improvement:

1. choose an earlier window,
2. define/tune the rule,
3. evaluate the next unseen period,
4. move the window forward,
5. repeat.

Useful for detecting whether a strategy survives changing regimes.

Not required for the first vertical slice unless practical.

---

## 27. Cross-Instrument Validation

A rule that works only on one stock may be stock-specific noise.

Where appropriate, HARNS should test the same strategy configuration across:

- multiple stocks,
- multiple sectors,
- multiple market regimes.

This does not mean every strategy must work equally everywhere.

It means the scope of validity should be known.

---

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

## 29. Performance Metrics

[Explicit event rates](events/outcome-rates.md) distinguish positive peer-relative return
from full gap closure, and positive weekday endpoint return from a complete two-day
pattern. Counts and rates use completed selected observations; incomplete windows remain
visible and do not become failures or forecast-probability estimates.

Potential metrics include:

- cumulative return,
- benchmark return,
- benchmark difference,
- max drawdown,
- Sharpe ratio,
- hit/win rate,
- trade count,
- average trade return,
- median trade return,
- forward-return distribution,
- false-positive rate,
- cost-adjusted return.

Not every scenario needs every metric.

---

## 30. Win Rate

High win rate does not guarantee profitability.

Example:

```text
9 wins × +1
1 loss × -20
```

Win rate:

```text
90%
```

Net:

```text
negative
```

Strategy evaluation should consider payoff size and drawdown, not only win rate.

---

## 31. Drawdown

Maximum drawdown measures decline from a previous equity peak.

It is a key risk metric because two strategies with similar total return may expose the user to very different loss paths.

---

## 32. Sharpe Ratio

Sharpe is a risk-adjusted performance measure.

It should not be used as the only metric.

Assumptions, sampling frequency, and risk-free-rate treatment should be explicit if used in the final report.

The [implemented reproduced-ledger metrics](evaluation/strategy-metrics.md) freeze those conventions
in a separate A/B/C/D evaluation. They include session sample volatility, optional explicit
reference Sharpe, close drawdown/duration, closed-trade distributions/profit factor and
close exposure. No implicit risk-free rate or dependence-corrected annualization is claimed.

---

## 33. Event Study vs Full Trading Backtest

Use the [canonical definitions](../../architecture/domain-model.md#canonical-terminology). Event studies measure outcomes after defined events; position-based strategy evaluations additionally require tradable entry, sizing, risk, exit and cost assumptions.

Reversal, disclosure and catch-up scenarios may begin as event studies. The full course also requires reusable rule-based strategies and A–E variants, evaluated with consistent metrics and quality rules. An event-study-only first milestone does not satisfy the entire course deliverable.

---

## 34. Research Result

Measured research assessment uses the values owned by [DOMAIN_MODEL §37](../../architecture/domain-model.md#37-final-research-status), independent of lifecycle and human review.

The course also uses a finite educational analytical-label vocabulary:

```text
HOLD
WATCH
INVESTIGATE
POTENTIAL_CATCH_UP_CANDIDATE
TECHNICAL_REVERSAL_CANDIDATE
FUNDAMENTAL_IMPROVEMENT_CANDIDATE
REJECT_SIGNAL
ANALYSIS_UNSAFE
```

Labels summarize an assessed result; they do not override gates or authorize an order. Optional BUY/SELL labels are confined to educational simulation. Map unsafe/investigation labels to recorded gate reasons and assessment limitations; never substitute them for the separate state axes.

`INCONCLUSIVE` is an evidence-based outcome, not a generic response to every request. An inconclusive or unsafe result must identify concrete causes (for example, too few completed events, incompatible data basis, weak OOS evidence or a failed gate) and retain measured results that are still valid. Stronger labels likewise require stated, versioned scenario criteria; an LLM cannot choose a stronger measured assessment by wording alone.

---

## 35. Evidence

Deterministic scenario/evaluation outputs provide addressable evidence candidates, with values, units, periods and artifact references. Supporting and contradictory findings are both preserved.

[DOMAIN_MODEL](../../architecture/domain-model.md#29-evidence-item) owns the entities; [AI_AND_HARNESS](../harness/ai-policy.md#12-evidence-model) owns commitment, selection versions and post-generation verification. Research cannot silently discard failed configurations or unfavorable outcomes to improve the narrative.

---

## 36. Research Reproducibility

Each experiment should record:

- instrument/universe,
- time period,
- immutable snapshot IDs,
- scenario version,
- strategy version,
- parameters,
- cost model,
- benchmark,
- code/tool version,
- result artifact,
- warnings.

The research run pins immutable dataset snapshots and result artifacts, in its local workspace. Every reference must resolve to the same pinned bytes through export and replay. A provider refetch is a new input. Publication integrity and access are governed by [data policy](../market-data/provenance.md#24-dataset-snapshot-and-manifest).

When an LLM explains the findings, its actual model/checkpoint, prompt/input/output and verification records are tracked separately by the harness. Different inference endpoints or model versions must not rewrite the deterministic research result.

---

## 37. Course Examples and Their Limits

The local six-stock *BIST Algorithmic Trading Challenge* is a separate assignment reference, not the integrated project's 30-stock universe or a universal statistical acceptance rule. It specifies a shared strategy, per-stock benchmarks, at least three completed trades per stock and a trade-level notebook/report. Its passing threshold does not establish a research edge.

Week 3 supplies the common eight-part strategy framework, regime comparisons and examples of Volume Bubbles, Liquidity Swings, Support & Resistance Channels, and Dual-Phase Reversal. Those examples do not mandate implementing all four in HARNS. Do not fabricate buy/sell volume delta from daily OHLCV if the required inputs are absent.

Read-only teaching examples illustrate methodology but require review before reuse:

- Week 1's centered pivot window confirms a historical pivot using later bars. HARNS must delay detection to confirmation.
- `scenario2_thyao_weekday_patterns.py` filters for positive Thursday and Friday while summarizing those returns. That is a retrospective sequence description, not evidence of predictive Wednesday-time profitability.
- `scenario3_technical_reversal_events_3_periods.py` illustrates delayed RSI-trough confirmation, incomplete forward returns and overlapping full/recent windows. Those windows are not independent OOS tests. Static review also identified Supertrend NaN initialization and zero-loss RSI handling that require independent fixtures before reuse; no runtime validation is claimed.
- Example thresholds, cost constants, latest-data downloads and adjustment defaults are teaching choices, not verified HARNS contracts.

Keep instructor reference files read-only under `local_reference/`. During implementation, reusable calculations may be **ported and tested** as project modules, but the original scripts must not be silently treated as production-ready or modified in place. This document review does not execute or alter those reference scripts. [Course alignment](../../project/scope.md#course-reference-alignment) records source precedence and limitations.

---

## 38. Research Before Optimization

Preferred order:

```text
understand behavior
-> define hypothesis
-> implement baseline
-> validate
-> measure
-> identify failure modes
-> only then optimize
```

Do not begin with:

```text
search thousands of parameter combinations
-> pick highest return
```

---

## 39. Strategy Improvement

A strategy change should create a new version.

Example:

```text
breakout_v1
breakout_v2
```

Reason for change should be recorded.

Then:

- re-run historical tests,
- compare against baseline,
- evaluate out-of-sample,
- check costs,
- inspect whether event count collapsed.

---

## 40. Controlled Postmortem

When a previous research conclusion performs poorly:

1. inspect the original evidence,
2. inspect what changed,
3. identify whether the failure was data, regime, rule, risk, or randomness,
4. propose a hypothesis for improvement,
5. create a new version,
6. re-evaluate historically.

Do not rewrite the original record.

---

## 41. Future ML Research

This section concerns optional **numerical/predictive ML signals**, not the **group-developed generative financial LLM** in course scope. [MODEL_TRAINING_AND_EVALUATION](../harness/model-training-and-evaluation.md) owns LLM training/evaluation, while [AI and Harness](../harness/ai-policy.md#22-course-llm-development-and-future-machine-learning) owns runtime control; explanations must use approved research evidence.

Numerical ML may later support:

- event ranking,
- regime classification,
- probability estimates,
- anomaly detection,
- feature interaction discovery.

ML must be evaluated against deterministic baselines.

Training data and feature timing must remain point-in-time correct.

---

## 42. Research Anti-Patterns

Avoid:

- "RSI < 30 means buy",
- "low P/E means cheap",
- "USD rose, therefore stock falls",
- "the strategy made money once, therefore it works",
- "AI confidence = probability",
- "backtest profit = future profit",
- "more indicators = better strategy",
- "more agents = better reasoning",
- "higher win rate = better system".

---

## 43. Course MVP Definition

The course **research layer** is complete when HARNS can:

- run all four required scenarios,
- use reproducible data,
- preserve point-in-time semantics,
- run appropriate historical evaluation,
- compare against benchmarks,
- include realistic costs where relevant,
- create evidence bundles,
- produce warnings,
- feed approved results into the harness,
- and support human review/replay.

This checklist defines the research layer, not the entire course deliverable. The separate course-developed LLM, its held-out evaluation, the controlled MCP/harness A–E experiments, news/speech context demonstration and report are also course obligations and are owned by their respective documents. The research layer supplies them with reproducible evidence; it does not train or host the LLM itself.

---

## 44. Long-Term Extension

After the course milestone, the same research framework should support new markets by adding:

- providers,
- instrument mappings,
- market policies,
- capabilities,
- scenario adaptations where required.

Later research may also incorporate source-aware retrieval of disclosures, news and permitted video transcripts, plus postmortems of earlier outcomes. These are context/evaluation extensions rather than reasons to embed market-specific code into generic indicators. A cryptocurrency or FX instrument must not be forced through equity-specific fundamental scenarios when the required capability is absent.

The core research contract should remain stable.

---

## 45. Success Criteria

The research system is successful if:

- hypotheses can fail honestly,
- results can be reproduced,
- backtests cannot access future information,
- one stock does not require one-off code,
- strategy variants are versioned,
- weak sample sizes are not overstated,
- results are compared with relevant benchmarks,
- and AI explanations are grounded in measured evidence.
