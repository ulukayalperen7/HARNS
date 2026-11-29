# Deterministic price research

Use the CLI to capture prices, originate a deterministic study and reopen its retained
result. Strict and descriptive modes apply the same calendar and source identity
checks. [Calculation rules](methodology.md) · [Source admission](../market-data/provenance.md)

## Prerequisites

Run `uv sync --locked`. Use a dedicated SQLite file and an artifact directory outside
Git for isolated research. Replay requires both the saved metadata and the referenced
artifact bytes. See [SQLite storage](../market-data/sqlite-workspace.md) for defaults and backup guidance.

## Commands

```shell
mkdir -p artifacts/research
uv run --locked harns --database artifacts/research/harns.sqlite storage-init

# Schedule inspection is offline and does not require a database connection.
uv run --locked harns calendar --start 2024-04-08 --end 2024-04-16

uv run --locked harns --database artifacts/research/harns.sqlite capture BIMAS.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research
uv run --locked harns --database artifacts/research/harns.sqlite capture MGROS.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research
uv run --locked harns --database artifacts/research/harns.sqlite capture MAVI.IS --start 2024-01-01 --end 2026-09-11 --artifacts artifacts/research

# Substitute the returned immutable snapshot IDs. Rejected captures also get IDs.
uv run --locked harns --database artifacts/research/harns.sqlite catch-up --snapshot <BIMAS_ID> --snapshot <MGROS_ID> --snapshot <MAVI_ID> --start 2024-01-01 --as-of 2026-09-10 --artifacts artifacts/research

uv run --locked harns --database artifacts/research/harns.sqlite replay <RUN_ID> --artifacts artifacts/research
```

End dates are exclusive. `--as-of` is inclusive. The snapshot choices constitute an
**explicit research peer group**, not an automatic revision of the course sector map.
Current CLI selections are disposable unverified instrument bindings; authoritative
historical identity needs separate reference integration. Do not combine multiple
snapshots of the same listing as if they were independent peers.

`capture` returns 0 for accepted prices, 1 for an archived rejection, and 2 for an
operational failure. A source failure without capture bytes cannot publish a snapshot.
It does not create a fake empty dataset. Failed and selected response captures are
preserved where available, with provider parameters and dated diagnostics.

`catch-up` returns 1 for a stored ANALYSIS_UNSAFE report, 0 for a descriptive report,
and 2 for an operational/input failure. A blocked research result has a run ID and can
be replayed; it is distinct from a crashed operation. Database error strings are not
printed because they may contain connection secrets.

### Controlled catch-up studies

New study → New catch-up calculation and MCP `start_catchup` use the same durable
operation as this CLI command:

```sh
uv run --locked harns --database artifacts/research/harns.sqlite analyze-catch-up \
  --snapshot BIMAS_SNAPSHOT --snapshot MGROS_SNAPSHOT --snapshot MAVI_SNAPSHOT \
  --start 2024-01-01 --as-of 2026-09-10 --reference selected_group --descriptive \
  --attempt-id SUBMISSION_UUID --output catch-up.html
```

Select two to eight distinct instruments and a range inside every capture.
The controlled study fixes a 20-session ranking, a positive median reference
return for event selection, and 5/10/20-session horizons. The default lag threshold
is 0.05 as a fraction, or five percentage points. `selected_group` includes the
target in the median and `other_peers` excludes it. Report tables keep incomplete
windows, positive relative returns and full closure of the original gap separate.
Continued underperformance counts completed events with a strictly negative
relative return. Zero returns and unavailable horizons are separate cases.
Lag cause and candidate classification require comparable fundamental and macro
evidence that a price-only request cannot establish.

Completed descriptive runs can commit [registered catch-up evidence](../harness/ai-policy.md#registered-catch-up-measurement-evidence)
using the lifecycle ID. The evidence retains the explicit reference and both
outcome counts for each horizon. Verified interpretation reports the largest
measured lag and can be reviewed and closed through the desktop bridge.

Retry using the same submission UUID, source order and parameters. Read the
verified report again with `inspect-catch-up --run-id LIFECYCLE_UUID`. The
existing `catch-up` calculation and `replay` continue to address financial run
IDs directly. The controlled commands exit 0 for a retained inconclusive result,
1 for a retained block or cancellation, and 2 for an operational or input error.

### Chronological catch-up evaluation

Optional `--split 2026-01-01` selects source contract6/calculation4. Without it, source5
retains the unpartitioned contract and exact output semantics. The split must satisfy
`start < split <= as_of`. Two independently selected periods retain the same reference,
lookback, threshold and horizons: IS ends before the split, OOS starts at the split.
Historical price warmup is available in OOS; IS suppression state is not carried into it.
IS outcomes crossing the split remain incomplete and cannot enter summary denominators.
Their `incomplete_horizon` reason describes the period's cutoff rather than source absence.

Each period preserves its ranking, selected events, exclusions, suppression count and
per-horizon summaries. Nominal95% Wilson references separately describe positive relative
returns and full gap closures using completed selected events; zero completed samples
retain unavailable bounds. No universal sample threshold, p-value, independence, stable
effect or candidate certification follows. Common dates/peers and selected events can be
dependent. The inspected2026 partition is chronological OOS, not an untouched holdout.

The [five-question rehearsal](../../project/course/deterministic-acceptance.md)
records the course selection separately from this command's supported parameters.

## Strict and descriptive modes

Strict mode is the default. Current acquisition has no verified session close,
publication availability or historical adjustment policy, so **all current Yahoo
snapshots are ineligible for strict historical research**, even if acquisition succeeds.
The stored report records the block and does not execute analytics.

`--descriptive` explicitly allows latest-vintage, price-only measurement. It cannot
bypass a rejected capture or incompatible price semantics. It requires a pinned market
calendar and uses its complete scheduled-session grid, independent of provider row counts.
A missing intermediate bar invalidates the affected signal/outcome window; no
forward-filling, row dropping or shortening of horizons is performed. A date omitted
by every peer remains in the horizon and appears in per-snapshot coverage diagnostics.
Unexpected non-session labels block even descriptive measurement. Venue/timezone must
match the calendar; missing venue metadata blocks rather than being inferred from a ticker.

The CLI selects the bounded BIST equity calendar for 2024–2026. Source and analysis
intervals, including supplied warm-up history, must fit its coverage. The reference is
manually transcribed from official annual holiday notices, with source URL/SHA-256
references. Half-days are trading sessions even when settlement is closed. Weekends
and listed full closures are excluded. See [calendar sources](#scheduled-calendar-sources).

The annual notices define **scheduled** dates. Exceptional closures and historical
session-end/publication times remain unverified. No close timestamp or `known_at` is
assigned from these holiday tables. A date-only calendar cannot certify price adjustments
or make current Yahoo snapshots eligible for strict historical research.

A deliberately selected usable subset may be measured descriptively, but its results
are not the complete retail scenario. Never silently remove MGROS or another failed
instrument to make the requested group pass. Price-only output is INCONCLUSIVE /
INVESTIGATE, with no candidate recommendation, causal claim or investment advice.

## Stored weekday research

The single-series Scenario 2 workflow uses one explicitly chosen snapshot:

```shell
uv run --locked harns weekday --snapshot <SNAPSHOT_ID> --start 2024-01-01 --split 2026-01-01 --as-of 2026-09-10 --per-side-cost-bps 10 --descriptive --artifacts artifacts/research
uv run --locked harns replay <RUN_ID> --artifacts artifacts/research
```

Omit `--descriptive` to request strict research; current snapshots produce a stored
ANALYSIS_UNSAFE report without executing calculations. An original rejected snapshot
also remains blocked in descriptive mode; select a quarantine derivative explicitly
where appropriate. `--per-side-cost-bps` is mandatory and represents a hypothetical
cost sensitivity, not verified executable fills. Exit codes match `catch-up`.

The workflow pins snapshot ID, calendar artifact/digest, exact parameters and workflow/
calculation versions, verifies price integrity/count/identity/semantics, and reports
scheduled missing dates. Snapshot metadata must include expected quote currency; recapture
inputs lacking that evidence. Current provider metadata is excluded from report evidence.
No provider/model is called. Ordered stages, block reasons, quarantine lineage and
measurement warnings are saved. Identical `--attempt-id <UUID>` retries return the same
run; changed inputs/parameters conflict. Stored replay needs the report bytes, not price
artifacts or network access. Calendar coverage outside 2024–2026 fails explicitly.

IS uses `[start, split)` and OOS uses `[split, as_of]`; split-crossing weeks are excluded.
Monday returns require the prior scheduled close. Missing warm-up, holiday weeks and
partial windows are explicit exclusions/incomplete outcomes. The full weekday grid
comes from the independent calendar even where source rows are absent. The calculator's
[selection/outcome and cost rules](methodology.md#implemented-weekday-calculation-core)
apply unchanged. Successful descriptive output remains INCONCLUSIVE / INVESTIGATE.
See [course statistics](evaluation/statistics.md) for regime comparisons and sample limitations.

## Stored technical reversal research

The separate [stored technical indicator study](events/technical-indicators.md) exposes complete
OHLC/trend observations with SMA/EMA/KAMA/MACD and confirmation-date pivots. It does not
replace the event outcomes below or the required position-based backtests.

```shell
uv run --locked harns reversal --snapshot <SNAPSHOT_ID> --start 2024-01-01 --as-of 2026-09-10 --descriptive --artifacts artifacts/research
uv run --locked harns replay <RUN_ID> --artifacts artifacts/research
```

The command measures the [lower-band technical pilot](methodology.md#implemented-lower-band-technical-pilot)
over one pinned OHLC snapshot. It uses the shared single-series price quality policy
with `weekday`, plus archived volume-unit agreement. Current source snapshots remain
blocked in strict mode; rejected snapshots are never automatically quarantined. Missing
prices remain scheduled gaps and indicator histories restart after them. Source history
before study start can warm indicators; unavailable history is not invented.

CLI defaults are horizons 1/3/5/10, high-volume ratio 1.5 and small-sample threshold 20;
override them with `--horizons`, `--high-volume-ratio`, `--min-sample`. The complete
IndicatorConfig defaults are stored in the report; the CLI exposes no indicator-tuning
flags. The report pins snapshot/calendar/configuration and indicator/calculation/workflow
versions, retains cohort unknowns and incomplete outcomes, and records source/quarantine
evidence and limitations. Same-attempt retries and replay follow the existing protocol
and exit codes. Operational errors do not publish completed results.

Successful descriptive output remains INCONCLUSIVE / INVESTIGATE. Counts and endpoint
hit rates do not imply independent observations, significance, achievable fills or
profitability. The [technical event catalogue](events/technical-events.md) and its
[controlled study](events/technical-analysis.md) define the event families exposed
through the desktop and MCP.

## Explicit missing-OHLC quarantine

Strict acquisition rejects an entire response containing null OHLC. To retain usable
windows deliberately, publish a separate derivative from that archived rejection:

```shell
uv run --locked harns quarantine <REJECTED_SNAPSHOT_ID> --attempt-id <UUID> --artifacts artifacts/research
```

Use the returned derivative ID explicitly in `catch-up --descriptive`. The original
rejected snapshot and exact source bytes remain immutable. The derivative records its
parent, policy version, source/usable row counts, and every excluded date, zero-based
source row index and missing field. No prices are filled or reconstructed. The archived
expected quote currency is mandatory; captures without it require a fresh acquisition.
Malformed/duplicate/unordered labels, invalid retained bars and non-session exclusions
block publication. A matching attempt retry returns the same derivative.

Research reports expose the derivation and `explicit_missing_ohlc_quarantine` warning.
Excluded dates remain in the scheduled calendar: affected lookback/outcome windows are
invalid, and horizons never shrink across gaps. This does not grant strict eligibility
or establish adjustment/publication correctness.

## Calculations and reproducibility

The configuration records lookback (default 20 scheduled sessions), forward horizons (5/10/20),
lag threshold (0.05 return fraction) and minimum peer return (strictly above zero).
These are declared pilot parameters, not statistically established universal rules.
The threshold is a **fraction**: 0.05 means five percentage points.

For each target, calculate its lookback price return and the median return of the
other selected peers by default, then rank their difference. `--reference selected_group`
uses every selected stock, including the target, for the course sample question's sector
median. Historical events require a gap at least as negative as the threshold and positive
configured reference strength. The same reference applies to ranking, event selection,
forward returns and cumulative gap closure; see [question contracts](../../project/course/question-contracts.md).
For each horizon, report target forward return minus the declared reference median return.
Positive values count as outperformance; nonpositive values count as false positives
for that definition. Full closure of the initial gap is measured separately by comparing
target and peer cumulative returns from the original lookback anchor.

Keep all selected events and per-horizon incomplete reasons. Means, medians and hit
rates use only completed valid outcomes. Suppress later same-target signals through
the first event's longest configured horizon; preserve suppression and exclusion counts.
Arithmetic uses a fixed 28-digit Decimal context. No unseen forward outcome changes
event selection. No instrument-specific formula or LLM is involved.

This is a descriptive **event study**, not an executable trading backtest. A peer
median is not an investable portfolio. Benchmark portfolios, fills, sizing, transaction
costs, uncertainty estimates, OOS partitions, fundamental/macro corroboration and
strong-label criteria remain required before the full course scenario is complete.

Each run pins snapshot IDs, parameters, calculation/workflow versions, quality reasons,
calendar identity/hash, its exact artifact bytes and per-snapshot session coverage,
and an immutable JSON report. Current provider metadata can contain prices/news after
the analysis cutoff: retain it in archival metadata, but exclude it from research-report
evidence. Snapshot provenance and diagnostics remain linked without copying those facts.

`--attempt-id <UUID>` makes a research retry return the matching completed run; changed
inputs/configuration with that ID fail. A new attempt gets a new run identity. Calling
`capture` deliberately acquires a new snapshot, even if its content can be deduplicated.

`replay` displays the stored report, without fetching prices or invoking the calculation.
It verifies the report's hash/size and fails if the report is missing/corrupt. Stored-view
replay can succeed when price inputs are unavailable; recomputation requires their exact
artifacts. Neither operation silently replaces a snapshot from Yahoo.

## Source readiness

The [SQLite contract](../market-data/sqlite-workspace.md) owns publication and backup.
The [course data record](../../project/course/data-readiness.md) identifies the scheduled
gaps, source bases and availability evidence for the frozen selection.

## Scheduled calendar sources

See [disclosure reaction workflow](#disclosure-reaction-workflow) for explicit assumed
close clocks; the calendar sources below establish scheduled dates, not actual close times.

The reviewed reference configuration is `src/harns/data/bist_holidays.json`; the pure
calendar is in `domain/calendar.py` and its loader in `data/bist_calendar.py`. The local
source PDFs remain ignored. The packaged file contains transcribed dates and source
references, not downloaded documents or market prices.

- [Borsa İstanbul 2024 equity holiday notice](https://www.borsaistanbul.com/files/pay-piyasasi-2024-yili-tatil-tablosu.pdf)
- [Borsa İstanbul 2025 equity holiday notice](https://www.borsaistanbul.com/files/pay-piyasasi-2025-yili-tatil-tablosu.pdf)
- [Borsa İstanbul 2026 equity holiday notice](https://www.borsaistanbul.com/files/pay-piyasasi-2026-yili-tatil-tablosu.pdf)

An annual notice establishes a scheduled session. It cannot establish whether an
exceptional closure occurred, the actual close time or the availability of a
particular instrument's prices.

## Disclosure reaction workflow

Optional `disclosure-reaction --include-summary` selects source4/calculation3. It adds
per-horizon completed/incomplete counts, reason counts, strictly positive outcome counts
and arithmetic means/medians of stock returns and configured benchmark/peer return differences.
Only complete, available observations enter numeric denominators. With no completed
observations, means/medians remain null; missing outcomes are never zero returns. Summary statistics
describe the supplied events, not independent observations, cumulative abnormal returns,
fundamental-improvement groups, stable effects or causality.

Without the option, source1/2/3 reports preserve exact bytes. With it, original price
outcomes, issuer attachments, comparison requests and strict gates remain fixed; a
strictly blocked study retains null measurements and summaries. Report-package views
display the stored summary without recalculating it. Source data and generated outputs
remain private outside Git.

The [quarterly release study](evaluation/quarterly-releases.md) owns the course
filing windows and their coverage.

`disclosure-reaction` joins saved `import-kap` manifests to pinned stock/index/peer
snapshots. Use the same artifact root for source captures/evidence, prices and reports.
The command fetches no data and invokes no model. It needs an initialized SQLite database and the retained artifacts.

```shell
uv run --locked harns disclosure-reaction \
  --stock-snapshot STOCK_UUID --benchmark-snapshot INDEX_UUID \
  --peer-snapshot PEER_ONE_UUID --peer-snapshot PEER_TWO_UUID \
  --disclosure-manifest /private/references/filing.import.json \
  --as-of 2026-09-10T23:59:59+03:00 --artifacts artifacts/research
```

Strict mode stores `ANALYSIS_UNSAFE` with no measurements because publication/revisions,
price history, actual closes and issuer/peer bindings remain unverified. With no close
clock, price validation stops at the preceding scheduled date, excluding the cutoff day.

An explicit descriptive run additionally supplies `--descriptive --publication-timezone
Europe/Istanbul --full-close 18:10 --half-close 12:40`. These example clocks are declared
demonstration assumptions, not certified historical close times. All three are required;
strict mode rejects them. Market timezone comes from the pinned calendar. The displayed
source time is interpreted only as `assumed_available_at`; original `published_at` and
`known_at` remain null and eligibility remains false. Ambiguous/nonexistent local wall
times, out-of-coverage filing/cutoff dates and incompatible stock/index/peer semantics
are rejected or blocked. Descriptive price validation stops at the last completed
assumed session, including intraday cutoff handling.

Repeat `--disclosure-manifest` for distinct filings from one issuer. Stock selection is an
explicit unverified issuer binding; peer selection is fixed and unverified historically.
Source evidence/capture hashes are read-verified and exact capture bytes are reparsed
before measurement. Report references preserve the source chain. Rejected prices are not
silently repaired; explicit quarantine retains parent/exclusion lineage, and missing
intermediate prices still exclude their horizon. The price calculation produces no
EBITDA, ratio, fundamental change, causal effect or significance assessment. Optional
source-measurement attachments are described below.

Output includes the run ID, assumptions, metadata, quality gates and per-event 1/5/20
session returns and benchmark/peer-median differences where complete. The permitted
descriptive state is `INVESTIGATE`; exit 1 indicates `ANALYSIS_UNSAFE`, exit 2 a safe
input/storage failure. Reuse `--attempt-id` for identical retry; changed assumptions or
inputs conflict. Existing `harns replay RUN_UUID --artifacts artifacts/research` needs
only the report artifact and database metadata, without fetching original inputs.

### Controlled disclosure studies

New study → New disclosure reaction, CLI `analyze-disclosure-reaction`, and MCP
`start_disclosure_reaction` use the same durable registration and execution service.
Use a JSON request with these exact fields.

| Field | Contract |
|---|---|
| `snapshot_ids` | Ordered stock, market index and two to six sector peer snapshot UUIDs. The index uses `index-points`, and the equity roles use `quote-per-share`. |
| `disclosure_refs` | One to 64 retained KAP evidence references from a single issuer. Each reference contains `key`, `digest` and `size`. |
| `issuer_evidence` | Optional array of `disclosure_id`, `issuer_ref`, offset-bearing `assumed_available_at`, and `manifest` artifact reference. Use `[]` for price-only analysis. |
| `parameters` | Offset-bearing `as_of`, `assumptions`, and boolean `compare_issuer_periods`. The comparison flag requires issuer evidence. |
| `descriptive` | Boolean. Strict requires `assumptions: null`. Descriptive requires `publication_timezone`, `full_close`, and `half_close`. |

```sh
uv run --locked harns analyze-disclosure-reaction --request selection.json \
  --attempt-id SUBMISSION_UUID --output disclosure-reaction.html
uv run --locked harns inspect-disclosure-reaction --run-id LIFECYCLE_UUID
```

The desktop imports rendered KAP financial HTML and catalogs verified evidence
references. Paste an existing `import-disclosure` result or its `evidence` reference
to add a CLI import to the desktop catalog. To attach issuer observations, paste the
`import-issuer-metrics` manifest or its retained artifact reference. The underlying
evidence and source attachments must be in the same workspace artifact store.

The registered study always includes the 1, 5 and 20-session summary, including
exclusion counts and separate stock/index/sector differences. Reports separate
standalone-quarter EBITDA margin, independent leverage and issuer-reported leverage.
Price and issuer availability limits remain visible in the report. Inspection verifies
the replay against pinned artifacts and does not publish a new financial run.

A completed descriptive study can commit
[registered disclosure reaction evidence](../harness/ai-policy.md#registered-disclosure-reaction-evidence)
for verified claims, local interpretation, review and closure. Issuer metrics stay
outside that evidence.

### Optional issuer evidence

Repeat this option to attach a saved `import-issuer-metrics` manifest to a selected
filing, with an explicit issuer reference and aware assumed source availability:

```shell
# Add to disclosure-reaction with its existing stock/index/peer/disclosure options:
--issuer-evidence 1643116 issuer:tupras 2026-08-05T00:00:00+03:00 /private/references/issuer.import.json
```

The timestamp above is an explicit demonstration assumption, not verified publication
metadata. Each filing accepts one attachment; all attachments declare one issuer, and
every transcribed observation must match that issuer reference. This is an unverified
issuer-to-filing/stock binding; it does not establish legal identity or document linkage.
The command reads each manifest up to 64 KiB and never writes local paths to the report.

Before use, the [issuer loader](../market-data/issuer-metrics.md#read-only-evidence-verification) verifies
manifest types/counts and every referenced artifact, reproduces the existing report from
its exact retained transcription and sources, and requires identical references/counts.
Missing/corrupt/forged inputs fail without a completed run or new artifact writes by
verification. Source authenticity, transcription, accounting definitions and historical
vintages remain unverified even when artifact integrity passes.

With attachments, workflow version 2 adds `ISSUER_EVIDENCE_CHECKED` and `issuer_evidence`.
Without the option, version 1 retains identical report bytes and retry identity.
Price-return calculations and permitted analytical states are unchanged.

Strict mode retains only references/exclusions and remains `ANALYSIS_UNSAFE`. Descriptive
mode includes the source-claim report only when the assumed source time is on/after the
assumed filing time and on/before the analysis cutoff. Every observation period-end and
non-null inflation price-level date must also be on/before the assumed source date in
the filing’s assumed timezone. Failing any condition excludes the entire attachment’s
values; the independent descriptive price study can still run. References are retained
for audit, with an exclusion reason. Boundary comparisons use aware instants.

Included reports stay `descriptive_unverified`, `binding_verified=false` and
`point_in_time_eligible=false`. They do not become features known at the original event
anchor: source availability can be later than the filing. No fundamental-change
comparison, causal effect, comparable-quarter classification or investment advice is
produced. Source availability, issuer bindings, definition reconciliation and accounting
comparability remain prerequisites for full Scenario 4. Changed attachment inputs or
assumptions conflict on the same attempt ID; stored replay needs only report bytes.

`--compare-issuer-periods` additionally requests the separate [guarded changes artifact](../market-data/issuer-metrics.md#guarded-prior-year-period-changes)
for admitted issuer attachments. It requires at least one issuer binding. The explicit
mode uses workflow version3 and retains comparison refs/results under period_changes;
strict/future excluded attachments keep period_changes null. Without the flag the
version1/2 baseline report bytes are unchanged.
