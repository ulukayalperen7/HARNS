# Daily execution engine

`analytics.backtest.run_daily_backtest` evaluates explicit close-derived signals for one
instrument on an independent scheduled-session grid. It is a bounded deterministic
execution primitive. Source eligibility, strategy rules, tradability and portfolio
construction are separate caller responsibilities.

## Explicit policy

`DailyBacktestConfig` requires inclusive start/as_of dates, initial capital, commission
and adverse slippage in basis points, and a declared optional initial stop fraction.
Positions are long-only, unlevered integer normalized-price units; one position, no
pyramiding, cash interest or dividend cash credits. These units are not certified
historical shares when the source uses adjusted prices.

An entry/exit signal after close is pending until the next scheduled open. Affordable
quantity includes entry commission and is checked against actual aggregate value/fees
in both directions after the unit-cost estimate. Each fill records time, side, quantity,
slipped price, commission, reason and originating signal date where applicable. Flat
exits, unaffordable entries and entries with an open position have explicit skip records.

Opening gaps below an existing stop exit at open; otherwise an intrabar low touching the
stop exits at that stop, followed by sell slippage/commission. A pending signal exit fills
at open. Entry-day stops can trigger after entry. There is no take-profit, favorable
intrabar ordering, same-open re-entry or terminal liquidation. Last-close orders remain
pending and remaining positions are marked at final close.

## Results and integrity

Complete results retain fills, closed trades, skips, daily cash/quantity/close/equity,
final capital, realized/unrealized P&L, trade count and closed-trade win rate. Returns,
win rate and maximum drawdown are fractions. Initial capital participates in drawdown;
open positions are excluded from closed-trade win rate. No closed trades means win rate
is unavailable. Sharpe remains unavailable without a separately frozen convention.

Missing scheduled prices produce incomplete results with missing dates and unavailable
ledger/stat fields. They are not synthesized or removed from the calendar. Future input
contents cannot change earlier results. Incompatible identities/units, invalid OHLC,
contradictory signals and unsupported arithmetic ranges fail validation. Fixed28-digit
half-even Decimal arithmetic is independent of ambient/default contexts. Exact supplied
funding cannot be rounded upward to authorize a purchase or create a gain while flat.

`run_buy_and_hold` precommits to the first scheduled open with the same capital, sizing
and cost model, then holds. Strategy stops are disabled for this benchmark by definition.
XU100 index-point comparisons and multi-instrument portfolios are separate evaluations.

Authored fixtures independently check next-open sizing, two-sided fees, adverse fills,
gap/intrabar stops, terminal holdings/orders, missing sessions, drawdown and rounding
boundaries. They are synthetic arithmetic checks, not measured investment performance.

This engine does not complete Strategy A–E, OOS research design or course backtesting by
itself. A stored strategy application must pin signal/configuration/source versions and
retain source limits before any actual-source result can be interpreted.

## Stored technical Strategy A pilot

`application.backtest_research.run_sma_backtest` supplies an explicitly configured SMA
crossover strategy. It enters after fast crosses strictly above slow (previous equality
allowed) and exits after crossing strictly below. Missing/unready consecutive averages
break signal comparison. Full archived history warms features, while each execution
window starts flat and consumes only signals inside that window.

Full, research and chronological OOS windows are evaluated separately with equal initial
capital. Research ends before split_on and OOS starts there. No position or pending order
crosses between these independent windows. This is not a claim of an untouched holdout or
statistical significance. The pure engine supplies each window's strategy and same-cost
buy-and-hold results, return difference, realized/unrealized P&L, drawdown and trade counts.
Final marking deducts only executed costs, without an unexecuted terminal exit fee.

```shell
uv run --locked harns backtest-sma --snapshot SNAPSHOT_UUID \
  --start 2024-01-01 --split 2026-01-01 --as-of 2026-09-10 \
  --fast 20 --slow 50 --initial-cash 100000 --commission-bps 10 --slippage-bps 5 \
  --stop-loss-fraction 0.08 --descriptive --artifacts /private/references/research-artifacts
```

These are explicit experimental settings, not broker fee quotes, an optimized selection
or an instructor-mandated strategy. Capital, costs, periods and split are required; absence
of the optional stop is recorded as None. Capital currency follows the compatible price
snapshot and is exposed in the report/CLI. Index-point snapshots are excluded from share
sizing; XU100 comparison requires a separate aligned price-return calculation.

The workflow pins source fingerprint/prices, configuration artifact, calendar, strategy/
engine versions and eight strategy responsibilities. Every period retains its quality
gates, signals, full fills/trades/equity and incomplete reasons. CLI stdout exposes bounded
metrics and run refs. Retained retry/replay performs no provider/model calls. PostgreSQL
configuration uses HARNS_DATABASE_URL. Strict unverified sources block measurements; any
blocked/incomplete partition gives ANALYSIS_UNSAFE. Complete descriptive evaluations remain
INVESTIGATE and preserve source/time/corporate-action/tradability limitations.

Sector/issuer/macro/context filters B–E, an aligned XU100 comparator, multi-instrument
portfolio policies, full risk/statistical validation and controlled tool/harness exposure
remain required work. This pilot does not certify course backtest completion.
