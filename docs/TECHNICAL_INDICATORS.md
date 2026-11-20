# Pinned technical observations

`application.indicator_research.run_indicator_study` stores one quality-gated price
snapshot's OHLC and trend observations. It is deterministic evidence, not a trading
strategy, profitability evaluation or recommendation.

## Calculations

The existing OHLC family includes Bollinger bands, RSI and newly confirmed RSI troughs,
ATR, Supertrend direction, relative volume and displayed Ichimoku cloud components.
`IndicatorConfig` pins periods/multipliers. The implementation uses fixed 28-digit
half-even Decimal arithmetic, explicit seeds and controlled arithmetic-range errors.
Changing ambient context or Decimal defaults does not select a different calculation.

`analytics.trend.calculate_trend_indicators` adds:

- SMA over complete trailing close windows; default periods20/50/200.
- EMA with a period-SMA seed and alpha2/(period+1); default periods12/26.
- KAMA with a10-close SMA seed, then10-change efficiency ratio and squared adaptive
  smoothing between fast2/slow30 coefficients. Flat paths have efficiency ratio0.
- MACD fast12 EMA minus slow26 EMA, a9-observation EMA signal seeded from available
  MACD values, and histogram equal to MACD minus signal.
- Strict local low/high pivots with3 left and3 right neighbors. Ties do not qualify.
  A confirmed pivot records pivot_on and confirmed_on and appears only on the confirmation
  session. It is not backdated or automatically carried as an enduring support/resistance.

Formula references: [moving averages](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/moving-averages-simple-and-exponential),
[KAMA](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-overlays/kaufmans-adaptive-moving-average-kama),
[MACD](https://chartschool.stockcharts.com/table-of-contents/technical-indicators-and-overlays/technical-indicators/macd-moving-average-convergence-divergence-oscillator).
Exact seed/window conventions above define this implementation; they need not match an
external chart with a different warm-up history.

Missing scheduled bars emit missing points and reset both families' histories. Insufficient
warm-up values remain null. Future bar contents are ignored before calculation/validation.
Archived pre-window history warms indicators before requested-window output filtering.

## Stored command

```shell
uv run --locked harns indicators --snapshot SNAPSHOT_UUID \
  --start 2024-01-01 --as-of 2026-09-10 --descriptive \
  --artifacts /private/references/research-artifacts
```

Use the same SQLite workspace and artifact directory as the snapshot. No provider/network/model call occurs.
The CLI uses default indicator configurations; the typed application API accepts explicit
configurations. It emits run/report refs, count and latest requested OHLC/trend point only.
The full report retains both requested series, source quality/diagnostics, immutable
configuration artifact, snapshot fingerprint/price ref, calendar and calculation versions.
Retry/replay uses the existing immutable CompletedRun repository contract.

Strict mode blocks unverified historical source eligibility and emits no measurements.
Explicit descriptive mode retains identity, corporate-action/vintage and source-time
limitations. This command accepts session-date cutoffs, not intraday instants; a dated bar
is not proof it had been published at an intraday decision time. Pivots/indicators are
observations, not sufficient evidence for an allowed strong candidate label.

Reversal-event families, out-of-sample statistics and executable position backtests remain
separate required work. The lower-band event-study command is documented in
[deterministic research](DETERMINISTIC_RESEARCH.md#stored-technical-reversal-research).
