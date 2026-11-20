# Fixed-capital sleeve portfolios

`strategy-portfolio` sums actual net equity marks from one to30 exactly reproduced
single-target A–D performance runs. Each stock keeps its own equal initial capital,
cash, execution rules and costs. No rebalancing, cross-stock cash transfer, shared
position sizing or portfolio risk manager is simulated.

```sh
harns strategy-portfolio --source-run FIRST_PERFORMANCE_UUID \
  --source-run SECOND_PERFORMANCE_UUID --descriptive --artifacts PRIVATE_DIRECTORY
```

All sources must have the same strategy family, initial cash, currency, performance
conventions, calendar, period boundaries, mode and underlying SMA/execution configuration
(including costs and stops). Each sleeve's additional filter parameters are explicit in
the report and pinned source chain; their selection is not certified. The traded instruments must be distinct; peer inputs
to a sector filter are not extra portfolio positions. Nested portfolios are unsupported.
Source order is canonicalized, so reversed input order preserves identical attempts.
Omit `--descriptive` for strict mode; it must match every source.

## Wealth and measurements

For each full/research/OOS partition, sum the original verified equity marks at identical
scheduled dates. Aggregate initial cash is the sum of the actual sleeve allocations:
30 sleeves of100000 require3000000 initial capital. Returns are measured from this
wealth path, without reconstructing equity from rounded returns or averaging stock
returns. Each partition starts independently; its paths are not concatenated.

Strategy and buy-and-hold are aggregated separately over the same declared stocks.
Every declared sleeve must have a complete path for the chosen result. A missing sleeve
keeps that aggregate null with source run IDs and quality reasons; it is not replaced
with cash, dropped or silently excluded. Independently complete benchmark paths can
remain available when strategy paths are unavailable.

The report retains aggregate equity, dates, performance metrics and all source references.
It pools closed sleeve trades and commissions. Trade win rate, mean/median return and
profit factor therefore describe pooled sleeve trades, not capital-weighted portfolio
trades or independent trials. Closing exposure is the fraction of sessions with any
positive sleeve position; different instruments' share quantities are not added.
Costs already enter source equity and are not subtracted again. Open terminal positions
retain their source mark policy, without fictitious exit fees or earned cash interest.

Exact source performance and underlying ledgers must reproduce before aggregation. Source
eligibility and blocking reasons persist. Incomplete or blocked aggregate reports remain
`ANALYSIS_UNSAFE`; available descriptive results carry `INVESTIGATE`, without a stronger
signal or source certification. Reports are bounded2MiB; each source16MiB and each
equity vector10000 sessions. The command downloads nothing and calls no model.

## Opt-in closing holdings diagnostics

Add `--include-holdings` to `strategy-portfolio` to retain separately versioned
closing holdings diagnostics for strategy and buy-and-hold in each partition.
The default report bytes and request meaning are unchanged. Use a new attempt ID
when changing this option; a saved attempt cannot be reused for different output.

The calculator validates each reproduced sleeve's `cash + quantity * close == equity`
under the fixed Decimal context. It records aligned session vectors for summed cash,
summed marked long holdings, invested fraction, largest single position fraction and
number of distinct positive closing positions, plus the maximum simultaneous closing
position count. Both fractions divide by total net portfolio equity, including cash;
flat sessions have zero exposure and concentration. Quantities from different instruments
are never added. Strategy and benchmark availability remain independent: one missing
sleeve makes the corresponding diagnostics null and retains the unavailable source IDs.

These are ex-post closing marks in source-defined normalized-price units, not certified
historical share inventories or intraday peak exposures. Diagnostics do not alter sizing,
fills, stops, cash allocation, costs or assessment. The diagnostics describe fixed
sleeves and do not establish financial validity.
No model, provider acquisition or saved-report rewrite is involved. Source integrity and
exact reproduction remain mandatory; the existing report size bound still applies.

## Executed validation

Ten real-source cases cover the30-stock A cohort, the explicitly selected nine complete
full paths and A–D strict/descriptive single-sleeve controls. Independent checks match
11112 aggregate equity marks, actual initial capital, total returns, pooled trades and
fees. Exact read-only reproduction also matches with reversed source order.

The30-stock full-period portfolio is unavailable because21 source paths contain a
scheduled-price gap. All30 strategy paths complete in the inspected2026 OOS partition.
The nine-stock subset is an explicit completeness selection, not evidence for the whole
cohort. Four strict controls remain unsafe. Source vintages, adjustments, historical
identity and publication eligibility are not certified; OOS is not an untouched holdout.

Synthetic holdings tests independently check unequal price/quantity units, flat cash,
simultaneous positions, invested and largest-position fractions, mark consistency,
ambient Decimal context, missing sleeves, strict blocks, CLI opt-in and reversed source
retries. They establish implementation behavior, not actual-market investment validity.

## Opt-in closing risk gate

`strategy-portfolio` accepts `--max-closing-positions` (integer 0–30),
`--max-invested-fraction`, `--max-position-fraction` and `--max-drawdown-fraction`
(finite fractions 0–1). At least one supplied limit enables policy version 1 and
retains closing holdings automatically. Unspecified limits are not assessed.
Without limits, the report and retry meaning remain unchanged.

Each partition is assessed independently. Exposure and largest-position fractions
use positive total net portfolio equity including cash. Drawdown is a nonnegative
fraction below the running equity peak, initialized with that partition's aggregate
initial cash. Limits are inclusive: only observations strictly greater than a limit
produce a dated breach containing metric, observed value and limit. All strategy
partitions must be within limits; any breach gates the report to `ANALYSIS_UNSAFE`
and `BLOCKED_BY_RISK_POLICY` unless data quality already blocks it. Missing sleeve
evidence produces `UNKNOWN`, retains unavailable source IDs and remains unsafe;
unknown takes precedence in the aggregate risk status while dated known breaches
remain visible. Buy-and-hold is assessed separately for information and cannot
clear or trigger the strategy gate. A within-limits policy does not upgrade source
eligibility or remove data-quality blocks.

The immutable report pins the supplied limits, calculation version and denominator
rules. Changing limits requires a new attempt ID. This is an ex-post assessment of
reproduced closing marks. Regression coverage covers limit boundaries, dated breaches,
initial-capital drawdown, Decimal context, strict unknown evidence and retry policy
conflicts.

## Offline shared-cash buy simulation

`harns.analytics.shared_portfolio.run_shared_portfolio` exposes the version 1 Python
simulation. It takes canonical daily `PriceBar` series keyed by 2–30 instrument UUIDs,
an independent sorted session grid, a `DailyBacktestConfig` with stops disabled and an
explicit `SharedOrderRiskPolicy`. The inclusive window may contain up to 10,000 sessions.
All series must use compatible currency, timezone, adjustment basis, and share-price
and volume units. The caller supplies each completed-close `PortfolioBuy` with its
instrument UUID, signal date and positive integer quantity in normalized-price units.
Each run starts flat with one cash allocation.

- **Priority and conflicts.** Evaluate each close batch by ascending instrument UUID.
  Each accepted candidate reserves its full estimated debit and one position slot
  before the next candidate. Quantity is fixed. An existing position rejects a repeat
  buy. Duplicate candidates for one instrument at the same close make the whole batch
  unknown because the intended order and its effect on remaining cash are ambiguous.
- **Admission.** Check an existing position, cash including adverse buy slippage and
  commission, maximum open positions, then maximum single-position concentration.
  Both limits are inclusive. Concentration is the largest close-marked position over
  projected net equity, including residual cash after costs. The calculation includes
  existing holdings and earlier reservations in the batch at those same closes.
  Calculations use the fixed 28-digit Decimal convention. Subtracting a debit
  rounds cash down if necessary to avoid creating buying power.
- **Execution.** Try only accepted buys at the immediately following scheduled open.
  Fill the full quantity at the slipped open plus commission if the all-in debit is
  within that buy's reservation. A higher debit leaves the buy unfilled. Opening
  prices determine execution only. Released cash cannot revive rejected buys from
  the same batch. Final-close acceptances remain pending without debiting cash.
- **Missing evidence.** A missing scheduled bar for any declared instrument makes
  the affected batch and any pending execution at that session unknown. A missing bar
  or ambiguous batch blocks the remaining simulation. The result retains established
  decisions, executions and equity marks, labels later candidates
  `portfolio_state_unavailable` and withholds final equity. Input errors such as
  mismatched instrument IDs, incompatible units or invalid OHLC fail validation.

The result includes decision statuses and reasons, available cash, estimated debit
and projected risk values where evaluated. Separate execution records carry their own
status and reason. Closing marks include actual cash, position count, market value
and net equity. The limit applies to buy admission at the signal close. Prices can
move concentration after that assessment.

The first slice covers long-only buys with caller-set size, full fills at the open
and final marking of open holdings. Sells, stops, partial fills, sector or drawdown
order limits and continuous concentration enforcement are outside this simulation.
The Python calculator leaves source eligibility, artifact persistence and CLI/UI
wiring to integration. It uses supplied data offline. Fixed-sleeve aggregation,
closing diagnostics and independent backtest reproduction keep their own contracts.
