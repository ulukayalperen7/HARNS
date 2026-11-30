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

## Shared-cash portfolio simulation

Use `strategy-portfolio --source-run ID1 --source-run ID2 --shared-order-quantity N`
to simulate the verified A–D close signals against their pinned target OHLC bars.
Each partition starts flat with the sum of sleeve initial capital. The simulator
inherits commission, slippage and the protective stop from the common execution
configuration. The report retains the fixed sleeves and records the separate
shared-cash decisions, fills, closing wealth and risk breaches for each partition.
Unavailable strategy evidence withholds the shared result for that partition.

- At each close, distinct instruments compete for cash in ascending UUID order.
  An accepted buy reserves its full cost including fees and slippage. Admission
  checks available cash, existing holdings, maximum positions and concentration.
  Pending exits release no buying power at the signal close. Duplicate orders
  for one instrument at one close make the batch ambiguous.
- At the next scheduled open, gap stops execute first, then signal exits, then
  accepted entries. Entry risk is checked again at actual opening marks.
  With `--shared-partial-fills`, a higher opening price can reduce a buy to the
  largest whole quantity its reservation covers. An oversized exit can sell the
  remaining holding. The unfilled balance expires. Without this flag, the
  simulator requires full size. Daily volume supplies no execution assumption.
- A protective stop is a fraction below the slipped entry price. An opening gap
  through it sells at the opening price with adverse slippage. A subsequent
  touch of the stop by the session low sells at the stop with adverse slippage.
  Commission applies to each executed quantity. Final-close signals stay pending.
- Set `--shared-max-positions` and `--shared-max-position-fraction` to control
  exposure. Defaults are the number of declared instruments and a fraction of
  one. Every session checks concentration after opening trades and at the close,
  even without new signals. A breach marks the analysis unsafe. It does not
  force liquidation. Daily OHLC cannot establish tick-by-tick exposure.
- A missing scheduled bar or an ambiguous batch stops the wealth calculation.
  Established marks and decisions are retained, and final wealth is withheld.

The Python entry point `run_shared_portfolio` accepts 2–30 compatible
instruments and an independent grid of up to 10,000 sessions. Fill quantities
use normalized price units. Concentration divides position value by net equity
including cash. Sector and drawdown limits are outside shared order admission.

### Retained portfolio execution check

Set `WORKSPACE` to a copy of the private evaluation workspace containing the BIMAS
and CCOLA strategy A performance runs and their adjacent artifact store.

```sh
harns --database "$WORKSPACE/harns.sqlite" strategy-portfolio \
  --source-run 79ef9e99-626b-4503-b086-d45c03d78824 \
  --source-run 242c3a23-0746-4977-b06e-bae714d71434 \
  --shared-order-quantity 4 --shared-max-positions 1 --shared-partial-fills \
  --max-closing-positions 1 --descriptive
```

In the full-window shared account, check the four-unit buy signalled on 22 April
2024. Three units filled at the next scheduled open on 24 April with reason
`reservation_limited`. The shared account stayed within its one-position limit.
The fixed sleeves exceeded their one-position closing limit, giving the report
the assessment `BLOCKED_BY_RISK_POLICY`. For comparison, the retained portfolio
run is `b30e234b-0664-4e44-b058-020771387426`.
