# Technical reversal pilot

Build pure indicator and lower-Bollinger event-study functions before workflow integration.
Use existing PriceBar, an independent sorted unique scheduled grid, explicit as-of and
Decimal precision 28. No network, SQL, model or dependency change. Standard formulas are
small enough for independently hand-checked fixtures; a broad float-based TA dependency
would add platform/precision semantics this bounded pilot does not need. No library code
is copied or chart-platform parity claimed.

## Indicator contract

`calculate_indicators(bars, sessions, as_of, config)` returns one dated IndicatorPoint
per scheduled session through cutoff, including missing-bar rows. Validate observed
single-instrument OHLC/volume semantics; ignore future bars. A missing scheduled bar resets
all indicator histories/state. Missing volume affects only volume confirmation.

Defaults: Bollinger 20, multiplier 2, close SMA and population standard deviation; RSI14
Wilder smoothing seeded by mean of 14 close changes; flat gain/loss =>50, gain-only=>100,
loss-only=>0. ATR10 uses true range (first bar high-low), mean of first 10 ranges then
Wilder smoothing. Supertrend multiplier3, initialize bearish when ATR first exists, update
final bands using prior bands/close and change direction only on strict band breaks.
Unavailable/warm-up values are None, never bearish placeholders.

Relative volume is current volume divided by mean of the preceding 20 scheduled volumes,
excluding current. Unknown volume or zero prior mean =>None. RSI trough at t-1 requires
RSI[t-2] > RSI[t-1] < RSI[t]; confirmation is recorded at t, with pivot date t-1.
Ichimoku uses rolling high/low midpoints (9,26,52), span A mean of conversion/base,
span B 52-midpoint. Displayed cloud at t uses spans computed exactly 26 scheduled
positions earlier. No backward-shifted future close feature.

All periods are positive integer counts (BB>=2), multipliers positive finite Decimals.
Defaults are declared pilot assumptions, not optimized or universal parameters. Exact
seeds, population variance, flat RSI and 26-position shift are HARNS conventions.

## Event contract

`analyze_reversals(bars, sessions, config)` computes indicators internally and returns
dated lower-band touches, per-event 1/3/5/10 scheduled-close forward outcomes and summaries.
Touch means current low <= current close-computed lower band, recognized after bar close.
Every touch is retained, without overlap suppression. Each has three cohort flags:
all touches; same-day touch + newly confirmed prior-day RSI trough + relative volume
>=1.5; same-day touch + bearish Supertrend + close below both displayed cloud spans.
Unknown cohort inputs =>None, distinct from false; summaries report unknown counts.
The trough cohort does not relabel the prior day's touch or backdate its detection.

All cohorts share the touch-day close anchor. Forward return is close[t+h]/close[t]-1,
not an intraday maximum or executable fill. Positive endpoint returns are successes;
zero/negative are failures. Incomplete horizon or any missing scheduled intermediate
bar gives a retained unavailable outcome with reason, excluded from statistics. No
future input affects touch/cohort classification. Full history may warm up prior to
inclusive study start; all outputs obey as-of.

Report count, completed/incomplete, positive/nonpositive, hit rate, mean/median per
cohort/horizon. Warn for completed samples below explicit minimum (default20), overlapping
outcomes, multiple testing, close-based descriptive measurement and external source/time
eligibility. No advice or stability/significance claim. This is a bounded Scenario 3
pilot, not all required event families or a completed technical scenario.
