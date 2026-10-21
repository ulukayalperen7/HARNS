# HARNS — Data and Provenance

**Status:** Reconciled planning baseline; ready for ADR review

Owns data contracts, time semantics, provenance, snapshots and storage policy. Entity meanings are owned by [DOMAIN_MODEL](DOMAIN_MODEL.md); research use is governed by [RESEARCH_AND_BACKTESTING](RESEARCH_AND_BACKTESTING.md).

## 1. Purpose

This document defines how HARNS acquires, identifies, normalizes, timestamps, versions, stores, validates, and traces financial data.

Financial conclusions are only trustworthy if the underlying data can be reproduced and interpreted as it was known at the relevant time.

---

## 2. Data Principles

HARNS data handling should follow these principles:

1. Preserve source provenance.
2. Separate raw acquisition from normalized analytical data.
3. Use canonical provider-independent schemas.
4. Version datasets and derived artifacts.
5. Preserve point-in-time semantics.
6. Avoid look-ahead bias.
7. Keep market-specific behavior explicit.
8. Never silently overwrite historical research artifacts.
9. Treat external text as untrusted context.
10. Make missing or uncertain data visible.

---

## 3. Data Flow

```text
External Source
  -> Provider Acquisition
  -> Raw Artifact / Source Capture
  -> Normalization
  -> Canonical Data
  -> Quality Validation
  -> Immutable / Versioned Dataset Snapshot
  -> Analytics / Scenario / Backtest / Evidence
```

Providers acquire and map external data into canonical contracts through the normalization boundary. Original source capture precedes conversion. A captured library response must be labeled as such; a normalized export is never original source data.

Analytics and scenarios consume published snapshots; application orchestration requests acquisition separately. See [module ownership](ARCHITECTURE.md#5-recommended-module-boundaries).

---

## 4. Initial Data Sources

The first course implementation may use:

### Market Data

- Yahoo Finance / yfinance for historical BIST OHLCV and benchmark data.

### Fundamentals

- Fintables for financial statements, ratios, and company fundamentals where available.

### Disclosures

- KAP for official Turkish company disclosures and publication timing.

### Macro

- TCMB / EVDS
- TÜİK
- Federal Reserve / FRED where relevant

Examples:

- USD/TRY
- EUR/TRY
- domestic policy rates
- Fed policy rates
- inflation indicators

### Context

- selected financial news,
- selected public expert commentary,
- selected YouTube transcripts / speech-to-text.

Context does not replace deterministic financial data.

---

## 5. Future Data Sources

The core must allow future providers for:

- U.S. equities,
- crypto exchanges,
- FX,
- gold and commodities,
- ETFs and funds,
- licensed BIST market data,
- regulatory filings,
- alternative news sources,
- broker/account read-only data if later approved.

Adding a provider should not require rewriting analytics.

---

## 6. Canonical Instrument Identity

Use the [Instrument definition](DOMAIN_MODEL.md#3-instrument): one venue-specific listing or pair has a stable internal `instrument_id`. Provider symbols are dated aliases, never primary keys.

Mapping records preserve provider, alias, effective interval, source and availability metadata. Within a provider and effective interval, an alias must resolve unambiguously; ambiguous or missing mappings block acquisition for the affected instrument. Symbol changes preserve identity only when they describe the same listing; mergers or replacements require explicit mapping decisions.

---

## 7. Issuer vs Instrument

Where relevant, HARNS should distinguish:

- issuer,
- listed instrument,
- venue,
- share class,
- currency,
- derivative or spot instrument.

This matters because one issuer may have multiple instruments or listings.

The course MVP may implement only the subset required for BIST equities.

---

## 8. Universe

The course uses the instructor's fixed 30-stock cohort and simplified sector map, transcribed below from the project specification §5. This is a course reference list, not a claim about current index membership. Its Yahoo aliases are the listed ticker plus `.IS`, subject to identity validation at acquisition.

| Ticker | Simplified sector |
|---|---|
| ASELS | Technology / Defense |
| TUPRS | Petroleum / Refining |
| BIMAS | Retail Trade |
| THYAO | Transportation / Airlines |
| AKBNK | Banking |
| KCHOL | Holding / Investment |
| EREGL | Basic Metals / Steel |
| TCELL | Telecommunications |
| CCOLA | Food & Beverage |
| MGROS | Retail Trade |
| SASA | Chemicals / Plastics |
| TRALT | Mining |
| FROTO | Automotive |
| ENKAI | Construction |
| PGSUS | Transportation / Airlines |
| MPARK | Healthcare |
| EKGYO | Real Estate Investment Trust |
| GUBRF | Chemicals / Fertilizer |
| TURSG | Insurance |
| ENJSA | Electric Utilities |
| TTKOM | Telecommunications |
| OYAKC | Cement |
| AKSEN | Electric Utilities |
| ISMEN | Brokerage / Capital Markets |
| ARCLK | Durables / Machinery |
| ECILC | Healthcare / Pharmaceuticals |
| MAVI | Retail / Apparel |
| PETKM | Petrochemicals |
| TOASO | Automotive |
| KRDMD | Basic Metals / Steel |

Before an experiment, freeze a universe version and sector-map version with the selected experiment period, source, inclusion rules and exclusions. Membership references that exact universe version; it does not float to the latest version.

The specification §5 asks for membership rechecks, while §34 requires a frozen experiment cohort. Record the recheck source, time and discrepancies for each run without silently changing the frozen cohort. For historical dates, use date-appropriate membership evidence where available; today's check cannot establish past membership. An unavailable check is recorded as unverified.

If historical BIST 100 membership cannot be reconstructed, label results as research on the fixed course cohort with survivorship/selection limitations, not a survivorship-free historical BIST 100 backtest. Do not silently replace missing/delisted instruments with surviving ones.

Long-term membership history uses effective intervals and availability/provenance under [time policy](#15-time-semantics). The first slice may use a declared subset of the course cohort; full course completion requires the defined cohort and explicit coverage/exclusion reporting.

---

## 9. Classification

Use versioned sector/taxonomy mappings outside generic formulas. Each mapping identifies the instrument, taxonomy/version, sector/industry, effective interval and source; historical knowledge follows [time policy](#15-time-semantics).

The initial labels are the simplified course labels in [Universe](#8-universe), not an inferred international taxonomy. Several labels have only one instrument. Do not merge sectors or import extra banking peers from illustrative course examples silently. An approved peer extension needs a new documented research configuration. Insufficient peers produce a warning or an inconclusive result under the scenario policy.

---

## 10. Canonical Market Bar

The minimum `PriceBar` contract is:

| Field | Meaning |
|---|---|
| `instrument_id` | Stable HARNS listing/pair identity |
| `interval` | Declared interval; the first course slice uses daily session bars |
| `timestamp` | Timezone-aware UTC bar-end instant; not a date-only provider label |
| `session_date` | Local market session date; daily bars are identified by this date |
| `timezone` | Market timezone identifier used to interpret the session |
| `open/high/low/close` | Consistently based prices for the declared interval |
| `volume`, `volume_unit` | Nonnegative activity and its explicit unit; missing is not zero |
| `currency` | Quote currency/asset for prices |
| `adjustment_basis` | Declared basis under the corporate-action policy |
| `known_at` | Earliest safe availability, at or after completion of the bar |
| `source_ref`, `snapshot_id` | Source lineage and immutable published snapshot reference |

Timezone, interval, basis and snapshot metadata may be stored once in a manifest if they apply to every row and are unambiguously recoverable.

Daily timestamps derive from the actual session close, including half-days, under a versioned calendar. Preserve provider date labels separately in source capture. For future intraday bars, use half-open intervals `[start, end)`, labeled by end; a still-open bar is not a completed input.

Within one snapshot/basis, a daily bar is unique by `(instrument_id, interval, session_date)`; intraday uniqueness uses the bar-end timestamp. Conflicting duplicates fail validation; source-selection policy must be explicit before combining providers.

Reject invalid OHLC relationships, unresolvable currency/unit/basis and ambiguous session alignment. Preserve gaps; do not manufacture bars or silently forward-fill missing prices. Adjustment must be consistent across OHLC, and volume adjustment conventions must be recorded separately.

### Initial market time policy

BIST session dates use `Europe/Istanbul`; instants are stored in UTC and retain their market interpretation. Market policy owns the versioned calendar, holidays, half-days, closures and availability lag. Generic calculations consume that policy rather than assuming every Monday–Friday is a session or hard-coding trading hours.

Use official Borsa İstanbul session/holiday notices as the initial authority, with a captured/versioned schedule for the chosen period. The acquisition mechanism/library remains open. If a session close cannot be established, the affected bar is unusable for precise point-in-time decisions until resolved. A future 24/7 market supplies a different policy, including its daily boundary.

---

## 11. Corporate Actions and Return Policy

Initial supported baseline: **price returns excluding cash dividends**, on consistently split/bonus-adjusted prices where the adjustment factors and event treatment can be verified. This is not total return.

- Raw prices represent prices as quoted/traded in the source, before HARNS adjustments. Adjusted prices are transformed values; record action coverage, method, factor/version and anchor date.
- For supported splits/bonus issues, put prices on a consistent share basis. Never interpret a mechanical share-count change as a loss/gain. If action treatment cannot be established, exclude affected windows and report why.
- The initial baseline does not add cash dividends. Label it dividend-exclusive, including ex-dividend effects; do not present it as investor total return.
- A later dividend-inclusive mode must explicitly define reinvestment and benchmark treatment. If a provider series already includes dividends, never add them again. Do not use a dividend-adjusted series in the initial price-only baseline.
- Stock, buy-and-hold, XU100 and sector comparisons must share compatible price/total-return basis, currency, timestamps and horizon. Record the actual index variant; no silent price-index versus total-return comparison.
- Rights issues, mergers, spin-offs and other unsupported cases produce warnings and exclusions or a hard block when they invalidate required inputs. Symbol changes require identity resolution. Missing/delisting outcomes must be reported, never replaced with zero or silently dropped.
- Do not infer adjustment semantics from a column name or library default. Provider-specific support must be verified before publishing research-ready snapshots.

Signal inputs at T may use only adjustments known at T. Current back-adjusted series can embed later actions; if their timing cannot be reconstructed, they are not valid point-in-time signal inputs. Outcome measurement may account for actions after T, isolated from signal generation. A latest-vintage descriptive comparison must be labeled separately and cannot support a point-in-time strategy claim.

This deliberately limited policy permits honest initial research without implementing a universal corporate-action engine.

---

## 12. Fundamental Data

A canonical fundamental fact preserves:

```text
fact_id, issuer_id, applicable_instrument_ids
metric, value, unit, scale, currency
fiscal_period, period_start, period_end
period_basis (quarter / year-to-date / annual / instant)
statement_scope (for example consolidated), accounting_basis
published_at, known_at, ingested_at, revision_id
source_ref, schema_version
```

Issuer-level statements are not duplicated as unrelated facts for every listing. Instrument-specific valuation facts identify the relevant listing and price/share-count inputs.

Before calculating changes, establish compatible periods, scaling, consolidation and nominal/inflation-adjusted basis. Preserve restatements as revisions; do not mix them into earlier decisions. Bank-specific metrics must not blindly reuse industrial-company ratios. Unknown comparability produces an exclusion/warning, not a fabricated growth rate.

---

## 13. Macro Data

Macro observations may be revised after publication.

Conceptually:

```text
MacroObservation
  series_id
  observation_date
  value
  unit
  published_at
  known_at
  ingested_at
  revision_id
  source_ref
```

Historical research must follow [revision and visibility policy](#15-time-semantics); unavailable historical vintages are excluded from strict point-in-time use rather than silently substituted.

---

## 14. Context Item

News, disclosures, transcripts, and commentary should preserve source metadata.

Conceptually:

```text
ContextItem
  context_id
  source_type
  source_id
  title
  content_reference
  event_time
  published_at
  known_at
  ingested_at
  related_instruments
  source_reliability
  metadata
```

KAP disclosures should remain distinguishable from ordinary news.

A transcript should remain distinguishable from a regulatory disclosure.

---

## 15. Time Semantics

| Time | Meaning |
|---|---|
| `event_time` | When an event occurred |
| `period_end` | End of the reporting/measurement period, not availability |
| `published_at` | Source publication time, with actual known precision |
| `known_at` | Earliest time policy safely allows this version to inform a decision |
| `ingested_at` | When HARNS acquired this version |
| `as_of` | Historical research/decision cutoff |
| `revision_id/version` | Identity of the particular fact or artifact version |

**Public-information replay is the primary course semantic:** reconstruct information publicly available at the historical decision time using evidenced publication/availability. Later ingestion is allowed when the original historical version and its availability can be established.

**HARNS possession replay** additionally requires that HARNS had ingested the particular version by the decision time. It cannot claim HARNS possessed data before the system acquired it.

For every simulated decision T, signal generation may use only information with `known_at <= T`; possession replay also requires `ingested_at <= T`. Apply this per decision, not just once at the end of a backtest. Pin the selected visibility policy/version in the run.

Outcome evaluation may read later prices/actions after T to measure a declared horizon, subject to the evaluation dataset cutoff. Those values and derived outcome labels must never be exposed to signal generation, feature selection at T, or historical agent memory. A run distinguishes decision cutoff(s) from outcome-evaluation coverage.

### Unknown publication time

Never invent an exact timestamp. If only a reliable publication date and source timezone are known, retain date precision and conservatively allow use no earlier than the next market session opening after that entire local publication date. Record that this is a policy-derived lower bound, not the observed publication time. If even the date/timezone is unreliable, exclude the observation from point-in-time research. Quarter end is never a substitute.

### Revisions

Retain earlier versions; do not overwrite them. For a fact at T, select the latest version evidenced as available by T, recording its source and revision identity. Publication/availability of a correction belongs to the correction, not to the original release.

A newly downloaded revised value with only the original release date is not an original vintage. Exclude it from strict historical use unless a defensible version/availability record exists; disclose the coverage gap. No full vintage-data platform is required initially.

Apply these rules where relevant to fundamentals, macro, context, corporate actions, instrument mappings, universe membership and classifications. Distinguish the fixed course-cohort selection assumption from evidence of historical index membership.

---

## 16. Example: Quarterly Financial Statement

Example:

```text
Quarter ends:
2026-03-31

Financial statement published:
2026-05-10

Historical research as_of:
2026-04-15
```

The Q1 result must not be visible to that historical run.

This is a critical protection against look-ahead bias.

---

## 17. Raw Artifacts and Source Capture

Preserve received JSON, CSV, HTML, PDF, transcript or provider/library payloads where permitted. Record artifact ID, capture kind, media type, hash, acquisition time, source reference and relative artifact location.

Capture kind distinguishes original source bytes from a third-party library response that may already have transformed data. Normalized exports are derived artifacts, never original raw evidence. When retention is not permitted or raw bytes are unavailable, preserve permitted source metadata, explicitly record the limitation and do not promise byte-level source replay.

Captured artifacts are immutable. Secrets and authentication headers are excluded. Source retention must respect access/usage terms; original course files remain read-only outside version control.

---

## 18. Normalized Data

Raw data should be converted into canonical schemas.

Normalization responsibilities may include:

- column naming,
- numeric types,
- timezone handling,
- currency,
- instrument mapping,
- missing-value policy,
- provider metadata,
- corporate-action basis,
- schema validation.

Normalization should not contain research conclusions.

---

## 19. Derived Data

Derived data includes:

- technical indicators,
- sector-relative metrics,
- support/resistance zones,
- event tables,
- fundamental scores,
- strategy signals,
- backtest result tables.

Derived artifacts should record:

- source snapshot IDs,
- calculation/tool version,
- parameters,
- creation timestamp.

---

## 20. Storage Strategy

The initial storage strategy is:

### Raw Files

For immutable original material or accurately labeled source captures under [capture policy](#17-raw-artifacts-and-source-capture).

### Parquet

For analytical and time-series data such as:

- OHLCV,
- fundamentals history,
- macro history,
- indicators,
- event tables,
- backtest tables.

### SQLite

For metadata and relational state such as:

- instruments,
- universes,
- dataset manifests,
- research runs,
- evidence metadata,
- run transitions,
- human reviews,
- model/prompt versions,
- decision logs.

This is appropriate for a local, single-user university and personal research system.

---

## 21. DuckDB

DuckDB may be used as a local analytical query engine over Parquet.

It should be considered a convenience/query layer, not the domain source of truth.

Its use should remain replaceable.

---

## 22. PostgreSQL

PostgreSQL is not required initially.

A later migration may be justified by:

- multiple users,
- concurrent workers,
- persistent background jobs,
- larger metadata volume,
- access control,
- shared portfolio state,
- hosted deployment.

Repository interfaces should reduce migration cost, but migration should not be assumed to be automatic.

---

## 23. Storage Scope

SQLite metadata, Parquet analytical data and immutable source captures are the initial storage decision. No additional database is needed for the course. Future storage changes require a measured requirement; see [deferred decisions](OPEN_QUESTIONS.md#post-mvp).

---

## 24. Dataset Snapshot and Manifest

A logical dataset may have many snapshots. `snapshot_id` identifies exactly one immutable published snapshot; `dataset_id` identifies the logical series/collection. A ResearchRun pins `snapshot_id` values, never a floating "latest" dataset reference.

Each manifest contains:

- snapshot ID, logical dataset ID, dataset type and version;
- schema and normalization/calculation versions, parameters and market-policy version;
- universe/sector-map versions where applicable;
- provider/source versions, capture references and retrieval times;
- artifact relative locations, content hashes and row counts;
- instrument/time coverage, price/volume units and adjustment basis;
- visibility policy and availability/revision limitations;
- quality results, warnings and publication time.

A refetch produces a new snapshot identity even if its bytes match; immutable content may be deduplicated. Existing completed runs retain their original references. Corrections publish new snapshots with lineage to the superseded snapshot. Do not silently mutate published files or manifests.

### Publication protocol

1. Acquire source data for a recorded acquisition attempt.
2. Save/source-reference the immutable raw artifact or accurately labeled source capture.
3. Normalize into canonical contracts.
4. Validate schema, identity, time, basis, coverage and quality.
5. Write and finalize the immutable analytical artifact.
6. Compute/verify hashes and manifest metadata.
7. Publish the DatasetSnapshot manifest in SQLite only after referenced artifacts are complete.
8. Make only published snapshots passing hard validation available to research; warnings remain attached and scenario-specific gates still apply.

A failed/incomplete write is not a valid snapshot. Missing or hash-mismatched artifacts make the snapshot unavailable for execution; never silently refetch to repair the input of an old run.

Use an attempt/publication identity so retrying the same interrupted operation cannot duplicate a committed manifest. A deliberate refetch is a new attempt/snapshot. Persist state changes atomically within SQLite; finalized orphan files can be reconciled after a crash. This is a local publication protocol, not a distributed transaction.

Retention and backups must preserve the manifests and artifacts referenced by completed runs together. A content hash verifies bytes, not financial correctness.

---

## 25. Provenance

Every important result should be traceable backward.

Example chain:

```text
AI claim
  |
Evidence E4
  |
Scenario result
  |
Derived event table
  |
Normalized OHLCV snapshot
  |
Yahoo provider response
```

A user should be able to inspect how a conclusion was produced.

---

## 26. Data Quality

Quality checks may include:

- missing timestamps,
- duplicated rows,
- invalid OHLC values,
- negative volume,
- unexpected timezone,
- currency mismatch,
- insufficient history,
- stale data,
- missing disclosure timestamp,
- broken provider response,
- unsupported schema version,
- inconsistent universe membership.

Quality warnings should be preserved rather than discarded.

---

## 27. Provider Failure

External providers can fail.

HARNS should distinguish:

- no data exists,
- provider is temporarily unavailable,
- provider returned malformed data,
- authentication failed,
- rate limit exceeded,
- coverage is incomplete.

These should not all become the same generic exception.

Future provider fallback may be added where justified.

---

## 28. Source Reliability

Context sources should carry source type and reliability metadata.

An official disclosure and an analyst social-media post are not equivalent evidence.

Example conceptual categories:

```text
official disclosure
official macro source
company investor relations
licensed / established financial news
selected expert commentary
unverified social content
```

Exact scoring rules are not yet finalized.

---

## 29. News and Transcript Ingestion

Course context ingestion follows this conceptual path:

```text
source
  |
fetch
  |
raw artifact
  |
deduplicate
  |
entity resolution
  |
timestamp normalization
  |
event/topic extraction
  |
ContextItem
```

An approved LLM call may assist with extraction. Preserve permitted source text/excerpts and metadata under [capture policy](#17-raw-artifacts-and-source-capture), including video URL, speaker/channel, publication time and segment time ranges. Record any retention/replay limitation; do not claim unavailable original text can be replayed.

---

## 30. Data Licensing

Data licensing must be considered separately from technical access.

A source being technically downloadable does not automatically mean it is suitable for redistribution or commercial use.

The course/personal system should preserve provider/source metadata so that future productization does not require reconstructing provenance from scratch.

---

## 31. Schema Versioning

Canonical schemas should carry a version.

Example:

```text
schema_version = 1
```

Breaking schema changes should require explicit migration or adapter logic.

Historical artifacts should remain interpretable.

---

## 32. Reproducibility

A research run should record enough information to rebuild or closely reproduce the analysis:

- `as_of`,
- instrument/universe,
- immutable snapshot IDs,
- source/provider versions,
- tool versions,
- scenario version,
- strategy version,
- parameters,
- prompt/model versions where relevant.

---

## 33. Backtest Data Isolation

Historical testing should use versioned historical inputs.

Backtest code must not:

- silently fetch today's fundamentals,
- use revised future information without policy,
- use current universe membership for all historical dates,
- use current sector mappings if historical classification matters,
- use future prices during signal generation.

---

## 34. Privacy and Secrets

The following must never be committed to the repository:

- API keys,
- tokens,
- passwords,
- broker credentials,
- private account data.

Secrets should be injected through environment/secrets mechanisms.

Personal portfolio or account information, if added later, should remain separate from public research artifacts.

---

## 35. Future Multi-Asset Data Extension

The shared data architecture should support multiple asset classes without forcing identical semantics.

Example:

```text
Canonical concepts:
  Instrument
  PriceBar
  Currency
  Timestamp
  Source
  Provenance

Market-specific concepts:
  KAP disclosure
  SEC filing
  crypto funding rate
  exchange session
  24/7 calendar
```

Shared where semantics are genuinely shared.

Separate where market behavior differs.

---

## 36. Success Criteria

The data architecture is successful if:

- a research result can be traced back to source data,
- point-in-time historical analysis avoids future information,
- a provider can be replaced without rewriting analytics,
- adding a new BIST instrument does not require new analysis code,
- future markets can map into canonical contracts,
- historical dataset versions remain reproducible,
- and data uncertainty is visible rather than hidden.
