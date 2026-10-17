# HARNS — Research and Backtesting

**Status:** Draft

## 1. Purpose

This document defines how HARNS turns financial ideas into explicit research questions, scenarios, strategies, historical tests, evidence, and conclusions.

The goal is not to search until a profitable-looking result appears.

The goal is to create reproducible financial research that can be challenged, repeated, compared, and rejected when the evidence is weak.

---

## 2. Research Principle

> **A strategy is not a magic formula. It is a structured question asked to the market.**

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

Reference lifecycle:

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
Risk + Statistical Checks
  |
  v
Evidence Bundle
  |
  v
AI Explanation
  |
  v
Human Review
  |
  v
Later Outcome Evaluation
```

---

## 4. Scenario vs Strategy

These concepts are related but different.

### Scenario

A structured research question.

Example:

> Do stocks that lag a strong sector later catch up?

A scenario may be descriptive/statistical and may not immediately define a trade.

### Strategy

An explicit set of entry/exit/risk-management rules.

Example:

> Enter a lagging stock only when sector strength, technical confirmation, and liquidity conditions satisfy defined rules.

A scenario can produce evidence used by one or more strategies.

---

## 5. Mandatory Course Scenarios

HARNS must implement the four required scenarios.

### Scenario 1 — Sector Relative-Value / Catch-Up

Question:

> Which stocks are lagging strong peers, and do similar laggards historically catch up?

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
- warn about data snooping.

A visible pattern may be random.

---

## 7. Scenario 3 — Technical Reversal Event

Question:

> Under which technical conditions do reversals repeat, how often, and with what forward-return distribution?

Potential evidence:

- Bollinger lower-band events,
- RSI local extrema,
- KAMA slope/turn,
- Supertrend flip,
- Ichimoku context,
- support/resistance,
- volume confirmation.

Important principle:

> A detected event is not automatically a BUY signal.

It is a historical event that must be measured.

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
- Net Debt / EBITDA.

Required discipline:

- use publication/known time,
- never expose future financial statements to earlier dates,
- compare subsequent returns against XU100 and sector peers,
- preserve point-in-time data.

---

## 9. Technical Research Inputs

Course-relevant indicators include:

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
- volume.

These are features, not truths.

No indicator should be treated as a guaranteed signal.

---

## 10. Fundamental Research Inputs

Potential categories:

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

### Valuation

- P/E,
- P/B,
- EV/EBITDA.

The system should interpret metrics together rather than treat one ratio as decisive.

---

## 11. Macro Context

Potential inputs:

- USD/TRY,
- EUR/TRY,
- TCMB policy rate,
- Fed policy rate,
- inflation,
- macro regime labels.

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
- source metadata must be preserved.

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

Conceptual:

```text
StrategyDefinition
  input_data
  signal_detection
  filters
  entry
  initial_stop
  trade_management
  exit
  evaluation
```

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
instrument_id = ASELS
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

The exact cost model should be explicit and versioned.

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

The course specification suggests comparing progressively richer evidence sets.

Example:

```text
A — Technical Only
B — Technical + Sector Relative
C — Technical + Sector + Fundamental
D — Full Structured + Macro
E — Full Contextual + Verified News/Speech
```

HARNS should be able to evaluate variants using consistent backtest and quality rules.

---

## 29. Performance Metrics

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

---

## 33. Event Study vs Full Trading Backtest

Not every scenario requires a position-based trading simulation.

### Event Study

Useful for:

- reversal events,
- earnings/fundamental disclosures,
- sector catch-up.

Measures:

```text
event detected
-> forward return after N days
```

### Trading Backtest

Useful when the rule defines:

- entry,
- position,
- stop,
- exit,
- costs.

HARNS should choose the appropriate evaluation method rather than force every scenario into a trading engine.

---

## 34. Research Result

The research layer should produce states such as:

```text
SUPPORTED
WEAKLY_SUPPORTED
CONTRADICTED
INCONCLUSIVE
BLOCKED_BY_DATA_QUALITY
```

Course-friendly analytical labels may additionally include:

```text
WATCH
INVESTIGATE
POTENTIAL_CATCH_UP_CANDIDATE
TECHNICAL_REVERSAL_CANDIDATE
ANALYSIS_UNSAFE
```

These are not guaranteed trading instructions.

---

## 35. Evidence

Backtest outputs should become inspectable evidence.

Example:

```text
E1: instrument lagged sector median by 8%
E2: KAMA slope turned positive
E3: 17 similar historical events found
E4: median 5-day relative return was +2.4%
E5: result weakened during sideways regimes
```

Contradicting evidence should be preserved.

---

## 36. Research Reproducibility

Each experiment should record:

- instrument/universe,
- time period,
- dataset version,
- scenario version,
- strategy version,
- parameters,
- cost model,
- benchmark,
- code/tool version,
- result artifact,
- warnings.

---

## 37. Quiz Lessons Incorporated

The earlier parameter-search exercise demonstrated several important rules:

- passing one stock does not imply generalization,
- minimum trade count matters,
- one parameter set may fail across different stocks,
- parameter search can easily become overfitting,
- failed configurations are useful results,
- a strategy should be evaluated across multiple assets/regimes.

These principles should become explicit test and reporting rules in HARNS.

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

ML may later support:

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

The course research layer is complete when HARNS can:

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

---

## 44. Long-Term Extension

After the course milestone, the same research framework should support new markets by adding:

- providers,
- instrument mappings,
- market policies,
- capabilities,
- scenario adaptations where required.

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
