# Pinned Technical Indicator Study

Expose the existing OHLC indicator calculations and new trend calculations through one
stored deterministic use case. Keep financial formulas in analytics, source quality and
pinning in application services, and bounded display in the CLI.

One price snapshot and scheduled calendar provide the historical warm-up. Calculate
Bollinger/RSI/ATR/Supertrend/relative volume/Ichimoku and SMA/EMA/KAMA/MACD/confirmed pivots.
Missing scheduled bars reset state; unavailable warm-up values stay null. Pivots appear
only at confirmation, never as information available on the pivot day.

The configuration uses session dates through as_of, not intraday timestamps or verified
publication instants. Strict mode blocks unverified sources. Explicit descriptive mode
retains source identity, corporate-action/vintage and close-availability limitations.
Output rows are restricted to the requested window; input warm-up remains pinned.

Persist exact snapshot/calendar/config refs and the complete result. Retry/replay follows
CompletedRun. CLI returns run/report refs, counts and the last requested observation only.
No model call, new dependency, source data in Git or buy/target conclusion. This implements
indicator evidence, not a trading strategy or all reversal-event families.
