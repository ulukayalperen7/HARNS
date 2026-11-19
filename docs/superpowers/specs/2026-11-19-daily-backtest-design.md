# Bounded Daily Execution Engine

Implement the next deterministic course primitive: a daily, long-only, unlevered,
single-instrument simulation. This is a declared experimental execution policy, not an
instructor-specified trading rule. The engine consumes explicit close-derived entry/exit
signals; strategy rule generation and cumulative A–E feature filters are separate adapters.

Require initial capital, commission/slippage basis points and optional fixed initial
stop-loss fraction explicitly. Size one position using affordable integer units including
entry commission; no borrowing, pyramiding, fractional units or cash interest. Consistent
price/currency/unit semantics are mandatory. Source historical eligibility and actual
tradability remain caller gates. Adjusted-price units are not certified historical shares.

A signal first known after close executes at the next scheduled session open. Missing
scheduled bars make the requested simulation incomplete: return explicit missing dates
without publishing a completed return/ledger or compressing the calendar. Future input
values cannot affect results through the cutoff. Contradictory same-day entry/exit signals
are invalid. Pending terminal signals remain unexecuted.

Apply adverse slippage and commission to each actual fill. An existing long position
gapping below its stop exits at open; an intrabar stop touch exits at the stop, then sell
slippage/commission. A pending close-derived exit executes at open; no same-open re-entry.
Entry-day stops can trigger after entry. No take-profit or favorable intrabar assumption.

Mark remaining positions at final close without fabricating a liquidation. Report cash,
quantity, fills, closed trades, realized/unrealized P&L and daily close equity. Price-only
returns exclude dividend cash credits and assume normalized price units; retain that limit.
Drawdown includes initial capital. Closed-trade win rate excludes open positions. Sharpe
is unavailable without a separately frozen convention. A same-policy buy-and-hold benchmark
uses the first scheduled open, identical capital/units/costs and final marking. XU100 point
returns and multi-instrument portfolios remain separate application work.

Use independent authored next-open, fee, adverse-slippage, gap/intrabar-stop, terminal-open,
missing-calendar and drawdown calculations. Full fixed Decimal context and controlled
arithmetic-range errors are required. No provider calls, dependencies, model logic, actual
source values or generated results enter this primitive.
