# Reproduced strategy performance metrics

`strategy-metrics` produces a separate immutable evaluation of a pinned A/B/C/D backtest.
It reproduces the original strategy and source chain before using any ledger values.
D reproduction includes C/B/A and structured source bundles; a stored return scalar alone
is insufficient. Execution, signals, fills and original reports remain intact.

```shell
uv run --locked harns strategy-metrics --source-run RUN_UUID \
  --sessions-per-year 252 --descriptive --artifacts /private/research/artifacts
```

The annualizer is required and is an explicit reporting convention, not a claim that
every year contains252 BIST sessions. Omitting `--risk-free-per-session` leaves Sharpe
null with risk_free_not_supplied. An explicit0 is a zero-reference sensitivity, not a
verified risk-free yield. A policy interest rate is never automatically substituted.
The constant reference changes differential-return metrics; it does not add interest
to simulated cash or alter measured wealth.

## Exact conventions

- The first session return includes initial cash immediately before the first scheduled
  open through first close; subsequent returns use adjacent closing equity ratios.
  Equity already contains executed costs. Reported commission totals are not deducted again.
- Total return uses final marked equity relative to initial cash. Close drawdown includes
  initial cash as a peak. Duration counts closing observations below the most recent peak,
  including an unrecovered final drawdown. It is not intraday drawdown.
- Volatility is sample standard deviation (N-1) of session returns. Ex-post Sharpe is
  mean differential return / sample standard deviation of differential returns, using
  the explicitly supplied constant reference. Fewer than2 observations or zero variability
  produce null ratios with a reason, never infinity.
- Annualized volatility and Sharpe multiply by sqrt(sessions_per_year). Serial correlation
  and compounding can invalidate that scaling; it is a declared reference convention,
  not dependence-adjusted inference or a forecast. See [Sharpe's method and time-dependence
  discussion](https://web.stanford.edu/~wfsharpe/art/sr/SR.htm).
- Closed-trade statistics preserve winners/losers/breakevens, win rate and mean/median net
  trade returns. Profit factor is positive closed PnL / absolute negative closed PnL.
  No losing trades or no closed trades yield null with a reason. Open-position value
  remains in equity metrics and is excluded from closed-trade statistics.
- Close exposure is the fraction of closing marks with a positive position. Same-session
  intraday positions that finish flat do not count; this is not exact time in market.

The pure API is `PerformanceInput`, `PerformanceConfig` and `measure_performance` in
`analytics.performance`. Positive finite Decimal equity, aligned integer quantities and
finite closed-trade/commission vectors are required. Arithmetic isolates the shared
28-digit context. Source consistency and currency/economic semantics are caller gates.

## Comparisons and unavailable inputs

Full/research/out-of-sample partitions retain their original independent flat initial
capital, dates and assumptions. Al-tut/buy-and-hold metrics use the complete original A
ledger. B/C/D resolve their pinned benchmark ledger references, reproduce A and verify
configuration and period alignment; they do not reconstruct a path from a scalar return.

Blocked or incomplete strategy periods retain null metrics and their source reasons.
A separately valid benchmark can remain measurable while C/D fundamental or macro
requirements block the strategy. A null strategy is never reported as zero-return cash.
Source assessment and false historical eligibility remain visible and are not upgraded by
metric calculation. Retry and stored-view replay use the existing immutable run repository.

The [fixed-capital sleeve aggregation](../backtesting/portfolio-risk.md) measures summed
verified wealth separately, without shared sizing, cash transfers or rebalancing.
These metrics do not complete shared portfolio risk simulation, dependence-aware/regime robustness,
source coverage or broader historical coverage. They do not integrate the deferred harness
or train a model. Price-only wealth still excludes dividend cash credits and inherits
the recorded corporate-action/tradability/source-vintage limitations.
