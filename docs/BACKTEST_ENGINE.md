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
