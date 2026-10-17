# HARNS — Data and Provenance

**Status:** Draft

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
     |
     v
Provider Adapter
     |
     v
Raw Artifact
     |
     v
Normalization
     |
     v
Canonical Dataset
     |
     v
Quality Checks
     |
     v
Versioned Snapshot
     |
     +--------> Analytics
     +--------> Scenarios
     +--------> Backtest
     +--------> Evidence
```

Analytics should read normalized/versioned datasets rather than calling external providers directly.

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

Provider symbols are not stable domain identities.

HARNS should maintain an internal instrument identity.

Conceptually:

```text
Instrument
  internal_id
  symbol
  issuer_id
  venue
  market
  asset_class
  quote_currency
  timezone
  instrument_type
```

Provider mappings are separate.

Example:

```text
Instrument:
  internal_id = ...
  symbol = THYAO
  venue = BIST

Provider Symbol Mapping:
  yahoo = THYAO.IS
```

This prevents provider-specific naming from leaking into the core.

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

A universe is a versioned set of instruments.

Conceptually:

```text
Universe
  universe_id
  name
  version
  effective_from
  effective_to
  membership
  inclusion_rules
  source
```

Example:

```text
BIST 100
as of 2026-10-18
```

Universe history matters because index membership changes.

Using today's BIST 100 constituents for all historical periods may introduce survivorship bias.

---

## 9. Classification

Sector and industry membership should not be permanently hard-coded into analytical code.

Conceptually:

```text
Classification
  instrument_id
  taxonomy
  sector
  industry
  effective_from
  effective_to
  source
```

Historical classification may matter for long-running research.

---

## 10. Canonical Market Bar

A provider-independent market bar may contain:

```text
PriceBar
  instrument_id
  timestamp
  interval
  open
  high
  low
  close
  volume
  currency
  adjustment_basis
  source
```

Additional fields may be added when justified.

The core should not require Yahoo-specific column names.

---

## 11. Corporate Actions

Corporate actions may affect historical prices and backtests.

Examples:

- dividends,
- stock splits,
- rights issues,
- bonus issues,
- symbol changes,
- mergers.

HARNS must have an explicit policy for adjusted and unadjusted price usage.

The exact provider-specific implementation is still to be defined.

This policy must be documented before strategy results depend on it.

---

## 12. Fundamental Data

A fundamental fact should preserve more than only a value.

Conceptually:

```text
FundamentalFact
  instrument_id
  metric
  value
  unit
  currency
  fiscal_period
  period_end
  published_at
  known_at
  source
  revision
  schema_version
```

This enables point-in-time research.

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
  revision_id
  source
```

Historical research should use the value available at the relevant `as_of` time where possible.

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

Financial systems require multiple concepts of time.

At minimum, HARNS should distinguish where applicable:

### `event_time`

When the underlying event happened.

### `published_at`

When the source published the information.

### `known_at`

The earliest time HARNS considers the information safely available for a decision.

### `ingested_at`

When HARNS actually acquired the data.

### `as_of`

The research cutoff time.

A backtest must not use information with `known_at > as_of`.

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

## 17. Raw Artifacts

HARNS should preserve original source artifacts when practical.

Examples:

- downloaded JSON,
- CSV,
- HTML snapshots,
- PDFs,
- transcript files,
- provider payloads.

Raw artifacts should be treated as immutable evidence of what was received.

They may be referenced by hash or artifact ID.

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

- source dataset versions,
- calculation/tool version,
- parameters,
- creation timestamp.

---

## 20. Storage Strategy

The initial storage strategy is:

### Raw Files

For original source material.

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

## 23. Why Not MongoDB Initially

The primary HARNS data problems are:

- time series,
- tabular analytics,
- reproducible historical datasets,
- relational metadata,
- research-run history,
- evidence links,
- versioning.

These fit SQLite + Parquet well.

MongoDB may be reconsidered only if a concrete document-oriented requirement later justifies it.

It is not part of the initial architecture.

---

## 24. Dataset Manifest

Each versioned dataset should be traceable.

Conceptually:

```text
DatasetManifest
  dataset_id
  version
  dataset_type
  universe_version
  provider_id
  provider_version
  retrieved_at
  coverage_start
  coverage_end
  row_count
  schema_version
  raw_artifact_ids
  content_hash
  warnings
```

This enables reproduction and replay.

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

Future ingestion may follow:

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

The LLM may assist with extraction, but the original text and source metadata must remain available.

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
- dataset versions,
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
