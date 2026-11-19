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
