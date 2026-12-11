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

This engine does not complete Strategy A–E, OOS research design or research validation by
itself. A stored strategy application must pin signal/configuration/source versions and
retain source limits before any actual-source result can be interpreted.

## Stored technical Strategy A pilot

`application.backtest_research.run_sma_backtest` supplies an explicitly configured SMA
crossover strategy. It enters after fast crosses strictly above slow (previous equality
allowed) and exits after crossing strictly below. Missing/unready consecutive averages
break signal comparison. Full archived history warms features, while each execution
window starts flat and consumes only signals inside that window.

Each window requires at least one ready consecutive SMA comparison. Insufficient warm-up
blocks measurements with `no_ready_sma_comparison_in_window`; a ready strategy with no
crossovers remains a valid flat evaluation.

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
or suitability for another research profile. Capital, costs, periods and split are required; absence
of the optional stop is recorded as None. Capital currency follows the compatible price
snapshot and is exposed in the report/CLI. Index-point snapshots are excluded from share
sizing; XU100 comparison requires a separate aligned price-return calculation.

The workflow pins source fingerprint/prices, configuration artifact, calendar, strategy/
engine versions and eight strategy responsibilities. Every period retains its quality
gates, signals, full fills/trades/equity and incomplete reasons. CLI stdout exposes bounded
metrics and run refs. Retained retry/replay performs no provider/model calls. Use the same SQLite workspace and artifact directory as the inputs. Strict unverified sources block measurements; any
blocked/incomplete partition gives ANALYSIS_UNSAFE. Complete descriptive evaluations remain
INVESTIGATE and preserve source/time/corporate-action/tradability limitations.

An aligned XU100 comparison is available separately; see [cohort and index evidence](../evaluation/cohort-and-index.md).
Contextual filter E, multi-instrument portfolio policies, full risk/statistical
validation and controlled tool/harness exposure remain required work. These pilots do not
certify broader strategy effectiveness.

## Stored sector Strategy B pilot

`application.sector_research.run_sector_backtest` reproduces a retained SMA source run
read-only, then filters its entries. `analytics.sector_filter` owns the fixed predicate:
the target trailing simple return minus the median of all selected peer returns must
be at most the negative configured minimum lag, and the peer median must be positive.
This is an explicit experimental rule, not a universal catch-up criterion.

The frozen configuration fixes the exact peer group. Every peer has an explicit snapshot
binding; no automatic broader-sector substitution or shrinking of the selected group is
allowed. Code aliases are lexical checks and do not certify historical identity. A
singleton blocks evaluation. One peer is permitted with a retained limitation. Target and
all peers require every scheduled close in the lookback window; missing/unready evidence
is unknown, not a failed or passing decision. Unknown entries are suppressed with reasons;
wholly unknown entry evidence blocks metrics. A source readiness/quality block also blocks B.

Only entry admission changes. Technical exits, costs, stop, sizing and independent windows
come from A. Passing entries use the same next-open engine; ready zero-entry windows may
validly stay flat. Reports retain decisions, selected-peer coverage, filtered signals and
B ledgers, plus scalar A/buy-and-hold comparisons referencing the source ledgers. A and
its index comparison are unchanged. The index adapter currently accepts SMA A sources.

```shell
uv run --locked harns backtest-sector --source-run SMA_RUN_UUID \
  --cohort-ref /private/references/course.ref.json --target-code EREGL \
  --peer KRDMD=PEER_SNAPSHOT_UUID --lookback 20 --minimum-lag 0.05 \
  --descriptive --artifacts /private/references/research-artifacts
```

The reference file contains only the retained cohort artifact's key/digest/size. CLI output
is bounded metrics/entry counts and run refs; full evidence stays in immutable artifacts.
Strict unverified sources/classifications suppress measurements. Complete descriptive
results remain INVESTIGATE without upgrading point-in-time eligibility or making advice.

## Fundamental admission prerequisite for C

`analytics.fundamental_filter.evaluate_fundamental_entries` evaluates an explicit experiment
from typed reported measures, recomputing issuer ratios and same-source prior-year changes.
Configuration requires issuer/scope/currency, margin period basis, minimum margin change
in fraction points, maximum leverage change in multiple points and maximum statement age.
The rule admits only when both changes meet those declared thresholds.

Each decision uses the latest release whose explicitly assumed availability instant is
at or before that decision. Unknown availability is excluded; ties are ambiguous. The
latest selected period needs both metrics on a compatible source/accounting/measurement
basis. Partial latest evidence cannot fall back to an earlier release or period. Period
end and price-level dates must not follow assumed availability; statement age uses period
end rather than download time. There is no annualization or quarter/YTD substitution.

Strict decisions remain unknown because transcription, historical identity, definition
and accounting/publication evidence are not certified. Descriptive decisions retain false
eligibility flags.

## Stored fundamental Strategy C pilot

`application.fundamental_research.run_fundamental_backtest` reproduces stored B evidence,
including its A source and exact peer bindings, before applying fundamental admission to
surviving entries. Issuer import manifests are retained refs and their transcription/ratio
reports are reproduced read-only. The issuer-to-target relationship remains an explicit
unverified binding. Exits, costs, stops, sizing and independent window policies are inherited.

Full/half-session close clocks must be explicitly assumed in the calendar's timezone.
Release availability is compared to each entry's assumed close; later information cannot
qualify that entry. Missing clocks block metrics. Every required unknown entry blocks its
period's performance, rather than selecting only trades with available fundamentals. A
zero-entry B window still requires a complete pass/fail fundamental readiness decision at
its final scheduled close. Absent fundamentals cannot become a validated flat C result.

Reports pin source B, manifests/source reports, calendar, configuration and clock assumptions;
retain decisions/filtered signals/C ledgers; and reference bounded B/A/buy-and-hold results.
Strict unverified inputs block measurements; complete descriptive results stay INVESTIGATE.
The index adapter accepts A sources, not C/D. Contextual E and full risk/statistical evaluation
remain required work.

```shell
uv run --locked harns backtest-fundamental --source-run SECTOR_RUN_UUID \
  --issuer-ref issuer:example --scope consolidated --currency TRY \
  --margin-period-basis quarter --minimum-margin-change 0.02 \
  --maximum-leverage-change 0 --max-statement-age-days 180 \
  --issuer-release RELEASE_ID 2026-08-05T00:00:00+03:00 /private/references/issuer.manifest.json \
  --assumed-full-close-time 18:10 --assumed-half-close-time 12:40 \
  --descriptive --artifacts /private/references/research-artifacts
```

Settings above describe an unoptimized experiment, and do not imply universal thresholds or
verified publication/close times. Repeat --issuer-release for each distinct pinned import;
use literal unknown when availability is unknown. No release is downloaded by this command.

## Stored macro Strategy D pilot

`application.macro_research.run_macro_backtest` reproduces C and its B/A/issuer source chain
read-only before evaluating only C-admitted entries. `analytics.macro_filter` applies four
required caller-configured ceilings: FX indicative spread fraction for both USD/EUR,
CBRT repo annual percent, Fed upper annual percent and CPI year-to-year percent. Spread
is selling/buying minus one; source indicative spreads do not replace execution costs.
These are explicit unoptimized experimental limits, not mandated or predictive rules.

Each binding maps a scheduled session to a retained verified macro bundle. Its cutoff
must equal the inherited assumed full/half-session close and its mode must match C.
All supplied bindings are checked, including unused bindings in blocked studies. Window,
FX fixing/effective-policy clocks and FX/CPI age policies must be consistent across dates;
the macro window may provide earlier warm-up but cannot start after the study. A final
study-cutoff bundle cannot qualify earlier entries.

Missing bindings or unavailable required components produce unknown, not a partial pass.
Any required unknown blocks period metrics. No-entry C windows still require complete
macro readiness at their final scheduled close. Only passing entries survive; exits,
costs, stops, sizing and independent full/research/OOS policies stay inherited. Reports
retain decisions, D ledgers, C comparison metrics and A/B/hold references. Complete
descriptive results stay INVESTIGATE; strict/incomplete sources suppress performance.

```shell
uv run --locked harns backtest-macro --source-run FUNDAMENTAL_RUN_UUID \
  --bundle-index /private/references/macro-bindings.json \
  --max-fx-spread-fraction 0.01 --max-cbrt-percent 100 \
  --max-fed-upper-percent 20 --max-cpi-yoy-percent 100 \
  --descriptive --artifacts /private/references/research-artifacts
```

The1MiB-bounded index contains schema_version="1" and bundles; each item has session_date
and bundle_ref (key/digest/size). It references retained per-decision reports rather than
fetching data or inventing publication times. Example limits are not an optimized setting.
Actual missing C/issuer/CPI evidence leaves D blocked; no real D investment performance is
certified. Contextual E, portfolios and broader statistical and risk validation remain work.
