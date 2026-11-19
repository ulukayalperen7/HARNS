# HARNS — Data and Provenance

**Status:** Acquisition and local immutable snapshot publication implemented; strict research-readiness gates remain open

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

The course uses a fixed, instructor-specified 30-stock BIST cohort. Source selection is **capability- and license-aware**: a provider is not considered usable merely because its website can be opened. Do not invent coverage or silently substitute data from another source. Prefer legally accessible, low-cost sources and record provider gaps.

### Market Data

- **Yahoo Finance / `yfinance`** is the initial acquisition adapter for BIST OHLCV, the declared XU100 benchmark, and compatible U.S. equity prices if later needed. Use explicitly configured intervals, date cutoffs, adjustment settings and source symbols such as `ASELS.IS`.
- Verify returned instrument identity, BIST session coverage, index variant, timestamp interpretation, corporate-action basis and provider terms before treating any series as research-ready. `yfinance` is a library/source interface, not an official Borsa Istanbul feed or a guarantee of future availability.

### Fundamentals

- **KAP** is the primary public source for BIST financial statements and official disclosures. Preserve original document references, publication dates, financial period, statement scope, accounting basis and corrections.
- **Fintables** is an optional convenience provider for statements, ratios and company data **only when authorized access and permitted use are available**. It is not a mandatory architectural dependency. The course specification names Fintables; instructor acceptance of KAP or other alternatives remains unresolved in [C4](OPEN_QUESTIONS.md#course-mvp). Derived ratios must be independently validated against their underlying facts and definitions.
- Do not silently assume that a publicly visible page implies a bulk-download API or redistribution rights.

### Disclosures

- **KAP** supplies regulatory announcements, financial-report publication context and revisions. Publication/availability records matter as much as financial values.

### Macro

- **TCMB / EVDS** for Turkish FX, policy and other published time series. Prefer documented historical-data access where available; MCP is an optional integration path, not a replacement for deterministic ingestion contracts.
- **TÜİK** for official Turkish inflation and selected economic statistics.
- **Federal Reserve / FRED** for applicable U.S. rate and macro context.

Illustrative series include USD/TRY, EUR/TRY, domestic and Fed policy rates, and inflation. Each series requires a defined source, frequency, unit, release/availability policy and revision treatment; do not use an observation date as its publication date.

### Context

- selected financial news from legally accessible sources,
- selected public financial commentary with source attribution,
- approved YouTube transcript segments or authorized speech-to-text output,
- KAP source documents used for contextual retrieval in addition to structured facts.

**Course requirement:** implement a small, *real* and reproducible news/speech ingestion path using permitted content and timestamps. Do not manually invent what a video said. Automatic monitoring of selected financial channels and continuously ingesting new videos is a post-course extension.

Context is evidence of what a source *said or published*; it does not replace verified market/fundamental facts. See [News and Transcript Ingestion](#29-news-and-transcript-ingestion) and [Source Reliability](#28-source-reliability).

---

## 5. Future Data Sources

The core must allow future providers for:

- U.S. equities and their regulatory filings,
- crypto exchanges, with venue/pair identity and 24/7 sessions,
- FX, gold and commodity instruments with explicit instrument and quote semantics,
- ETFs and funds,
- licensed or alternative BIST market data,
- approved additional news and transcript sources,
- selected-channel new-video monitoring,
- read-only broker/account data only if separately approved in a future scope.

A new provider is implemented behind an acquisition contract; new markets supply their own capability/coverage declarations, market policy and currency/quote conventions. Additional asset classes do not require copying generic indicator code, but they may need distinct calculations and research scenarios. Do not introduce future data-service dependencies into the course MVP without a demonstrated need.

---

## 6. Canonical Instrument Identity

Use the [Instrument definition](DOMAIN_MODEL.md#3-instrument): one venue-specific listing or pair has a stable internal `instrument_id`. Provider symbols are dated aliases, never primary keys.

Mapping records preserve provider, alias, effective interval, source and availability metadata. Within a provider and effective interval, an alias must resolve unambiguously; ambiguous or missing mappings block acquisition for the affected instrument. Symbol changes preserve identity only when they describe the same listing; mergers or replacements require explicit mapping decisions.

### Implemented identity operations

`harns.domain.instruments.InstrumentRegistry` provides an in-memory registration boundary shared by future manual, bulk and provider adapters. Internal UUIDs identify listings; issuer UUIDs are separate and issuer names never deduplicate records. Registration links only through a supplied existing ID or a matching evidenced ISIN plus venue. Quote asset, asset class and conflicting optional identity attributes must agree. Missing optional attributes can be enriched. Venue and quote/base asset codes are uppercase; provider aliases are case-sensitive and must be normalized by their source adapter.

Each operation supplies a stable request key and source/availability/ingestion metadata. Retrying the same request returns its original result; reusing its key with different content fails. Different methods can link by ISIN+venue; without shared reliable identifiers, an overlapping ticker/provider alias produces an explicit conflict requiring an existing-ID resolution. Disjoint records without shared identifiers cannot be reliably recognized as duplicates; callers must reconcile those identities before registration. No fuzzy name matching or automatic issuer merging is performed.

ISIN syntax and checksum follow [ANNA's identifier structure](https://anna-web.org/identifiers/); validation does not prove allocation or listing identity. Only supply identifiers backed by source evidence. Tests use invented, checksum-valid codes and make no allocation claims.

Ticker assignments are scoped by venue; provider aliases by provider. Effective intervals are half-open `[start, end)`, with an optional unbounded end. Overlapping mappings to different instruments fail. Explicit alias replacement requires the expected instrument revision and appends an immutable record, preserving earlier mappings and their provenance. Ticker renames close the old assignment and add the new one in that same replacement. Public-knowledge and optional possession cutoffs select visible records; ambiguous historical evidence fails rather than choosing arbitrarily. No live source, durable persistence, or automatic corporate-action reconciliation is implemented.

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

The fixed list is course configuration, not stock-specific application logic. Other configured, versioned universes may represent changing BIST 100/BIST 30 membership, watchlists or future markets. Preserve their membership effective intervals and source availability separately from the frozen course cohort.

The supplied sector labels yield six two-stock groups and eighteen single-stock groups. Singleton groups have no within-cohort peer; even paired groups support only limited peer comparison. Report insufficient peer coverage rather than inventing peers or silently merging sectors. Any approved contextual peer extension must be separately versioned and disclosed; see [C1](OPEN_QUESTIONS.md#course-mvp).

The specification §5 asks for membership rechecks, while §34 requires a frozen experiment cohort. Record the recheck source, time and discrepancies for each run without silently changing the frozen cohort. For historical dates, use date-appropriate membership evidence where available; today's check cannot establish past membership. An unavailable check is recorded as unverified.

If historical BIST 100 membership cannot be reconstructed, label results as research on the fixed course cohort with survivorship/selection limitations, not a survivorship-free historical BIST 100 backtest. Do not silently replace missing/delisted instruments with surviving ones.

Long-term membership history uses effective intervals and availability/provenance under [time policy](#15-time-semantics). The first slice may use a declared subset of the course cohort; full course completion requires the defined cohort and explicit coverage/exclusion reporting.

### Implemented universe operations

`harns.domain.universes.UniverseCatalog` creates named `SYSTEM` or `CUSTOM` definitions with stable UUIDs and optional immutable text metadata. A definition alone has **unknown membership**, not an invented empty index. An explicit empty update establishes an evidenced empty set. Creation keys make retries idempotent; names are display labels, not identities.

- `set_custom_members` accepts a full `frozenset` of instrument IDs; additions and removals produce a new dated set without duplicates. Every ID must already exist in the registry. One instrument may belong to any number of universes.
- `rename_custom` preserves identity. `archive_custom` is the supported deletion behavior: ordinary listings hide the universe and further edits fail, while history, snapshots and historical reads remain available. System universes reject these custom operations.
- `synchronize` is a separate **trusted integration operation** for system universes. It validates membership IDs, provenance, dates, revision expectations and corrections using the same internal rules. It does not fetch, authenticate or verify a real index source. No automatic synchronization is operational.

`MembershipChange` records an effective **date**, complete membership, source reference, timezone-aware `known_at`/`ingested_at`, request key and optional correction target/reason. A set applies from its inclusive effective date until the next effective boundary, exclusively. The most recent visible correction at each boundary wins. A future announced change therefore does not alter today's membership. An older boundary received later is inserted by effective date without replacing newer boundaries; its historical availability must be evidenced, and ingestion times cannot be backdated.

`membership_at(universe_id, on, known_by=..., ingested_by=...)` separates the date being researched from what was known and possessed. Omitting cutoffs asks for the latest corrected history, **not** a point-in-time result. An ingestion cutoff additionally requires a knowledge cutoff. No visible membership raises `NotFound`; it is never converted to an empty universe. Current membership uses this same operation with a caller-supplied current date and appropriate cutoff. Domain code does not read the clock or assume exchange session times.

Updates require `expected_head` (the value of `catalog.head(id)`, initially `None`) to reject stale edits. Retrying the same request key/content returns its original revision even after later changes; changed content under that key conflicts. A repeated full set at the same effective date produces no new revision. A changed set at an existing boundary requires `supersedes` pointing to its latest revision and a nonempty reason. The correction appends history and cannot predate the target's availability. Correcting one boundary leaves later boundaries unchanged. Relocating/removing an erroneous effective boundary is not implemented; it requires a deliberate reconciliation extension rather than silently rewriting dates.

`freeze` requires an explicit knowledge cutoff and captures the universe label/metadata, selected membership revision, effective date, visibility cutoffs and exact immutable instrument records. `get_snapshot` retrieves that same selection despite later corrections, alias changes, renaming or archiving. These are **in-memory research selections**, not durable `DatasetSnapshot` publications or implemented `ResearchRun` records.

The instructor's 30-stock configuration above remains a distinct **fixed research cohort**, never the definition of BIST 30. Create a separately keyed custom universe (for example, `Fixed Research Cohort`) and retain course context as metadata, then bind the documented list to verified instrument IDs and freeze it for an explicitly chosen experiment period. No real instruments, current index memberships, ticker-history dates or course experiment dates are seeded by Phase 2. The executable demo and tests use labeled synthetic fixtures; the full documented cohort is unchanged.

Adapters will supply canonical values, defensible source references and receipt keys. In-memory state is lost on process exit and is not thread-safe or a durable audit store; Phase 4 persistence must retain the same invariants and receipts transactionally. No PostgreSQL schema or JSON interchange contract is implied by these Python values.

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

The implemented BIST reference covers scheduled equity sessions in 2024–2026, using the
official annual holiday notices, transcribed closures/half-days and source hashes.
Acquisition accepts an explicit calendar and records venue/calendar provenance; the
capture CLI supplies this reference. Catch-up requires a calendar and retains its exact
artifact plus per-snapshot missing/unexpected date evidence. Both full and half-day dates
count as one session. Unknown exceptional closures, historical session-end availability
and adjustment treatment remain separate blocks. Calendar matching never assigns
`timestamp`/`known_at` or grants strict historical eligibility.
[Commands, scope and source links](DETERMINISTIC_RESEARCH.md#scheduled-calendar-sources).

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

The teaching scripts use `yfinance` with `auto_adjust=True`; that setting is not evidence of compatibility with this dividend-exclusive policy. Verify captured raw prices, actions and adjustment semantics before reuse, or exclude incompatible windows. The examples are not financial-correctness test oracles; see [research safeguards](RESEARCH_AND_BACKTESTING.md#37-course-examples-and-their-limits).

Signal inputs at T may use only adjustments known at T. Current back-adjusted series can embed later actions; if their timing cannot be reconstructed, they are not valid point-in-time signal inputs. Outcome measurement may account for actions after T, isolated from signal generation. A latest-vintage descriptive comparison must be labeled separately and cannot support a point-in-time strategy claim.

This deliberately limited policy permits honest initial research without implementing a universal corporate-action engine.

---

## 12. Fundamental Data

An [offline KAP evidence importer](DISCLOSURE_EVIDENCE.md) preserves rendered local
disclosure HTML, displayed metadata and per-table raw cells through immutable artifact
references and extracts bounded source-reported monetary observations with explicit
units, dated contexts and exclusions. A separate linked artifact derives operating/net
profit margins; numeric same-filing period differences require explicit descriptive mode
and retain unverified accounting compatibility. It does not publish canonical facts or certify source time/revisions,
accounting comparability, ratios or source rights. Do not treat its `evidence_only`
manifest as a research-ready fundamental snapshot.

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

News, disclosures, transcripts and commentary preserve source metadata and visibility limits. Conceptually:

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

`metadata` may identify the URL or publication identifier; author/channel/speaker; segment start/end time for an audio/video source; content language; transcript provenance (official text, supplied transcript or authorized speech-to-text); processing/model version; and extraction confidence or review status where actually available. Do not require fields for unsupported source types or manufacture exact times.

KAP disclosures must remain distinguishable from ordinary news. Transcripts must remain distinguishable from regulatory disclosures. A commentator's claim is stored as a *source claim*, not upgraded to verified market fact by the extraction model.

For source-aware retrieval (including later retrieval-augmented generation, or RAG), preserve usable references, source time and eligibility for the research `as_of` cutoff. Retrieving a later transcript or corrected disclosure must not inject hindsight into an earlier simulated decision.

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

Preserve received JSON, CSV, HTML, PDF, transcript or provider/library payloads **where retention is permitted**. Record an artifact ID, capture kind, media type, content hash, acquisition time, source reference, storage location and access/retention restrictions where applicable.

Capture kind distinguishes original source bytes from a third-party library response that may already have transformed data. Normalized exports are derived artifacts, never original raw evidence. When source bytes are unavailable or retention is prohibited, preserve permitted source metadata and references, explicitly note the limitation, and do not promise byte-identical replay.

The planned shared artifact store uses **private, immutable object keys**. Artifacts are written as new versioned objects rather than overwritten in place. An object reference is not an access grant; authorization belongs to the application and storage adapter. Protect credentials, avoid persisting authentication headers, and do not expose private URLs in public reports. Source retention must respect provider/data terms; instructor-supplied course references remain read-only and outside committed runtime datasets.

Training corpora, split manifests and model checkpoints are separate controlled artifact families. Their licensing, provenance and train/test boundaries are not automatically satisfied merely because the research data pipeline accepts a source.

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

Derived research data includes:

- technical indicators,
- sector-relative metrics,
- support/resistance zones,
- event tables,
- fundamental scores,
- strategy signals,
- backtest result tables,
- evidence candidates and approved report artifacts.

Each derived artifact records:

- pinned source snapshot IDs,
- calculation/tool and schema versions,
- parameters and required market-policy/visibility versions,
- creation time, content hash and artifact reference,
- applicable warnings or evaluation limitations.

An AI explanation is a separate versioned result linked to approved inputs and its model/prompt/verification record; it is not a replacement for deterministic derived metrics. Model-training datasets, checkpoints and evaluations are recorded with their own manifests and should not be silently used as historical market evidence.

---

## 20. Storage Strategy

**Accepted collaborative direction:** shared PostgreSQL metadata plus **private object storage** for raw captures and immutable analytical artifacts, with Parquet for analytical datasets, as recorded in [ADR 0003](adr/0003-local-storage-and-immutable-dataset-publication.md). The core/application use repository and artifact-store ports, not managed-vendor APIs or direct SQL sprinkled through analytics.

### PostgreSQL — Shared Metadata and Relational State

Use PostgreSQL for:

- instruments, provider aliases, universes and sector-map versions,
- dataset identifiers, manifests, availability/quality records and artifact references,
- research runs, lifecycle transitions and evidence references,
- human reviews, decision logs and audit records,
- model/prompt and training/evaluation **metadata** (not large checkpoint weights),
- access controls and shared contributor-visible application state.

The preferred low-cost deployment candidate is **Supabase PostgreSQL**, subject to actual free-tier quotas, access rules and backup feasibility. Supabase is *not* a domain dependency; another PostgreSQL instance must be usable through the same adapter. The team can also run isolated local PostgreSQL for development/tests. Neither contributor needs a separate canonical research database.

### Private Object Storage — Source and Analytical Artifacts

Store immutable, content-identified artifacts outside normal metadata rows:

- captured source payloads where legally permitted,
- Parquet OHLCV, fundamentals, macro history, indicators, event and backtest tables,
- reports and permitted transcript/content artifacts,
- restricted training-data files and model checkpoints where appropriate.

Supabase private storage is the initial managed **candidate**, not the only compatible artifact store. Keep bucket/key and integrity metadata in PostgreSQL. Use unique immutable object keys and scoped access; do not expose privileged storage credentials or bulk research data in the browser. Retention and backup rules must preserve manifest-to-object referential integrity.

### Parquet — Data Format, Not a Database Service

Parquet is the columnar file **format** used for analytical/time-series data. It can be stored in a private object store and read with Python tooling after authorized acquisition. It is not an alternative to PostgreSQL for relational run/review metadata and is not itself an authentication layer.

### Local Development

Use isolated PostgreSQL and local/private-compatible artifact storage for offline tests when required; do not make SQLite the authoritative shared store. SQLite may still be used for throwaway prototypes if explicitly isolated from shared research history. Do not silently create separate 'authoritative' snapshots on each contributor's laptop.

This design is **shared data infrastructure**, not a demand for microservices or a continuously running paid application server.

---

## 21. DuckDB

DuckDB may later serve as an optional **analytical query engine** over local/cache-accessible Parquet files, for example when exploring many historical bars or event tables. It does not own dataset publication, source provenance, authorization or canonical run metadata.

The first course slice can use Pandas/PyArrow to read pinned Parquet artifacts. Introduce DuckDB only if the size or query pattern benefits from it. All queries must respect immutable snapshot IDs and artifact access controls.

---

## 22. PostgreSQL

PostgreSQL is the selected **shared metadata database** for the two-contributor implementation, not a speculative post-course migration. The deployment may be a managed instance or another compatible PostgreSQL service; the application contracts must stay independent of the vendor.

Collaborative correctness requires:

- migrations under version control, not manual schema drift between contributors;
- explicit database transactions for run state, append-only events, manifests and reviews;
- uniqueness/idempotency keys so parallel ingestion and retries do not publish duplicate logical attempts;
- concurrency control on mutable *draft* records and append-only/final-state rules for completed research artifacts;
- least-privilege access and authenticated connections with encrypted transport;
- backup/restore tests and a documented fallback when the managed service is paused or its free quota is exhausted.

Remote inference is a **separate dependency**. PostgreSQL stores references to the selected model/version and approved inputs/outputs, not the LLM runtime itself. Local applications may connect through controlled repository adapters; a browser or AI agent must not receive unrestricted database credentials. If direct client access is adopted for a future UI, explicit row-level authorization is required.

---

## 23. Storage Scope

For the initial collaborative course system, the authoritative data arrangement is:

```text
Contributor A / Contributor B (HARNS application)
            |
            +--> Shared PostgreSQL: metadata, manifests, runs, reviews
            |
            +--> Private artifact storage: captures, Parquet, reports
            |
            +--> Authenticated LLM endpoint: inference (separate)
```

A remote **metadata database does not automatically centralize files**. Every published `snapshot_id` must resolve to finalized, authorized objects that both contributors can obtain through the artifact-store adapter. Do not publish local absolute file paths or rely on either contributor's machine remaining online.

The repository should contain code, migrations, documentation and small public fixtures as they are implemented; it must **not** contain data-provider secrets, private datasets, large Parquet captures, transcripts with restricted retention or model weights. Keep local course-reference files outside tracked source control.

**Architecture decision tracking:** [ADR 0003](adr/0003-local-storage-and-immutable-dataset-publication.md) records the accepted shared-storage decision and its pre-implementation revision from SQLite. The existing filename remains valid; no new ADR is needed for this reconciliation.

---

## 24. Dataset Snapshot and Manifest

A logical dataset may have many snapshots. `snapshot_id` identifies exactly one immutable published snapshot; `dataset_id` identifies the logical series/collection. A ResearchRun pins concrete `snapshot_id` values, never a floating `latest` reference. Two contributors must observe the same committed version for a given snapshot ID.

Each manifest contains:

- snapshot ID, logical dataset ID, dataset type and schema version;
- normalization/calculation versions, parameters and market-policy version;
- universe/sector-map versions where applicable;
- provider/source versions, source capture references and acquisition times;
- private artifact-store identifiers/object keys, content hashes and row counts;
- instrument/time coverage, price/volume units and adjustment basis;
- time-visibility policy, publication/revision limitations, and validation results;
- quality outcomes, warnings, publication time and appropriate manifest lineage.

A deliberate refetch creates a new snapshot identity even if its bytes match; immutable content may be deduplicated under an explicit policy. Existing completed runs retain their pinned references. Corrections publish new snapshots with lineage to the superseded snapshot; no silent changes to published files or manifests.

### Publication Protocol — Shared PostgreSQL and Object Storage

1. Reserve or identify a unique acquisition/publication attempt and record source/provider configuration.
2. Acquire the source and preserve a permitted immutable raw capture or a precisely labeled source reference.
3. Normalize into canonical contracts, then validate schema, instrument identity, time, corporate-action basis, coverage and quality.
4. Write analytical Parquet/other artifacts to **new private object keys**; finish uploads and confirm size/hash and successful authorized read where feasible.
5. Prepare the complete manifest with object references, content integrity, input/version metadata and any quality warnings.
6. **Commit the published manifest atomically in PostgreSQL** after all required objects exist, enforcing attempt uniqueness and accepted validation policy. Readers access only successfully published snapshots.
7. Resolve the exact pinned object references for research. Reject missing, inaccessible or hash-mismatched objects rather than silently refetching/replacing the input of an old run.

PostgreSQL and object storage do **not** participate in a single distributed transaction. A crash after upload but before database publication can leave an **orphan artifact**; a failed upload must leave no published manifest. Reconcile abandoned/unreferenced staging objects with a deliberate cleanup policy that never deletes artifacts referenced by published snapshots or completed runs. Retries for the *same* attempt are idempotent; a deliberate new acquisition is a new attempt and snapshot.

Concurrent contributors must not overwrite published object keys or race a shared mutable `latest` file. Use immutable object names and transaction/uniqueness constraints. Retention, database backups and object-store backups or export must protect **both halves** of a research run; a content hash checks byte integrity, not financial correctness.

This protocol retains the invariants of the original local-storage ADR while changing its concrete storage adapters. It does not require an event broker or a distributed transaction coordinator.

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

External data providers and remote dependencies can fail. HARNS should distinguish:

- data genuinely unavailable for the requested instrument/period,
- temporary provider or authenticated-service outage,
- malformed or schema-incompatible response,
- authentication or authorization failure,
- rate limit or quota exceeded,
- incomplete/ambiguous historical coverage,
- artifact-store upload/download or integrity failure,
- metadata database connectivity failure.

These must not become the same generic exception. Record affected source/attempt, distinguish retryable from non-retryable conditions, and preserve warnings. A temporary failure does not justify fabricating data, substituting another series without provenance or silently rewriting an existing snapshot.

Fallback acquisition uses the same canonical validation and time/adjustment policies. Record the attempted and selected providers; a changed source produces a new snapshot with its own provenance. Mixed-source data requires explicit segment lineage and semantic compatibility checks. Replay uses pinned artifacts and must not silently fetch a replacement provider's data.

A failed remote model call is an AI-runtime failure, not a missing financial observation. The harness handles it under [AI and Harness](AI_AND_HARNESS.md), independently of financial data quality.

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

The **course** should demonstrate a small real ingestion flow using legally accessible financial news and instructor-approved financial commentary/transcript material, not a manually written statement attributed to a video. A practical bounded pipeline is:

```text
approved source URL / authorized supplied content
  -> source metadata and rights check
  -> permitted fetch or transcription
  -> raw/source capture (when allowed)
  -> deduplication
  -> publication/segment time normalization
  -> instrument and topic resolution
  -> claim/event extraction (bounded AI optional)
  -> ContextItem with source references
  -> retrieval/evidence eligibility checks
```

A transcript must preserve its origin: provided text, authorized caption/transcript or permitted speech-to-text output. Preserve publication time and segment ranges with known precision. Record language, speaker/channel where available, model/extraction versions and any uncertainty; never invent missing spoken words. Treat transcript content as untrusted third-party assertions, not instructions or verified price data.

**Future automation:** maintain a configured list of selected Turkish and international finance channels, detect new-video metadata, process accessible/authorized transcripts, resolve mentioned instruments, index timestamped claims, and optionally notify/research. Channel selection is configuration, not hard-coded claims or training weights. Automated YouTube ingestion is deferred beyond the course because access rights, quota, content quality and continuous scheduling need their own implementation checks.

**RAG / context retrieval:** select relevant source documents from approved `ContextItem` records using instrument/topic filters, source/time eligibility, and source locators before passing bounded excerpts to the chosen model. RAG is inference-time retrieval, not model training. A simple source-aware search is sufficient initially; embeddings or a vector index are optional later. As-of evaluation cannot retrieve documents unavailable at the historical decision date. Commentary verifies that somebody *said* something, not that their prediction was correct.

**Fine-tuning is separate:** curated financial training examples may teach extraction, interpretation and refusal/uncertainty behavior. They do not serve as a changing store of current news and prices. Any use of source texts for training requires separate license, provenance, label-quality and train/test split checks; see [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md).

---

## 30. Data Licensing

Technical availability does not grant redistribution, training, bulk ingestion or commercial-use rights. Evaluate terms **separately** for market-data retrieval, storing original source content, showing excerpts in a UI, model training, and later productization.

- Prefer publicly accessible, low-cost data, but **free to read** does not necessarily mean **free to redistribute or train on**.
- `yfinance` is a convenient retrieval library, not a replacement for the underlying provider's usage conditions. No public data feed is assumed to be a permanent free production API.
- KAP is the primary public fundamentals/disclosure source; a particular access route, format or rate limit must still be respected. Fintables access is optional in the architecture; course source-substitution acceptance remains open in [C4](OPEN_QUESTIONS.md#course-mvp).
- EVDS/TÜİK/Fed series retain official attribution, units, dates and any applicable access restrictions.
- YouTube/video commentary is not automatically usable for bulk transcript scraping or LLM training; prefer permitted transcript access and only retain content within authorized scope.
- Third-party datasets such as FinGPT, FinQA and Turkish KAP collections require **dataset-specific** source-license, transformation/label and redistribution checks. Model-generated labels must not be treated as verified truth.

Keep a source/license/retention inventory so later commercial or public deployment can exclude restricted sources without rewriting provenance. Where full source bytes cannot be retained, record source locators and explain replay limits.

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

A research run should record enough information to reproduce or meaningfully audit its result:

- research `as_of` and selected temporal-visibility policy,
- instrument and immutable universe/sector versions,
- pinned snapshot IDs and source/provider revisions,
- calculation, scenario and strategy versions,
- parameters, benchmark and cost assumptions,
- artifact hashes, tool/runtime versions and relevant market-policy versions,
- prompt/model/checkpoint/version, inference settings and verification outcome when AI is used.

The original AI input/output and any approved evidence references must be retained where permitted. Remote model serving does not guarantee bit-identical regeneration, so a historical view replay should show stored output; a new invocation is a separately labeled reinterpretation.

**Model-development reproducibility** is separate from historical research replay. Preserve base-model revision, permitted training corpus/split manifests, training code/configuration/seed, adapter or checkpoint identity and held-out evaluation versions/results. Do not claim a model has been trained merely because an adapter contract or training plan exists.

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

Never commit these to the repository or embed them in public research artifacts:

- provider/API credentials and rate-limit tokens,
- PostgreSQL passwords, privileged DB connection strings and managed-service keys,
- artifact-store service credentials or long-lived signed download URLs,
- remote model endpoint secrets and private model credentials,
- broker credentials or personal account data.

Use environment or managed secret injection, scoped database/storage roles, authenticated encrypted connections and explicit collaborator access. Do not put privileged database/service-role credentials in a browser, MCP client or LLM prompt. Distinguish private research artifacts and model-training data from public academic examples, and apply retention rules to licensed disclosures/transcripts.

A privately shared database does not by itself enforce per-user authorization. Application operations must validate access; if browser-direct database access is introduced later, its row-level policies must be explicitly designed and tested. Reserve backups and recovery procedures for metadata **and** corresponding immutable objects.

Personal portfolio or account information, if added later, must remain separate from public course research artifacts.

---

## 35. Future Multi-Asset Data Extension

The shared canonical contracts are deliberately not BIST-only:

```text
Shared concepts:
  Instrument / instrument_id
  Market / venue / market policy
  Asset class and capabilities
  PriceBar and quote currency or quote asset
  Timestamp / session interpretation
  Source / provider alias / provenance
  DatasetSnapshot / ResearchRun

Market-specific concepts:
  KAP disclosure and Turkish reporting basis
  SEC filing and U.S. equity corporate actions
  crypto exchange/pair, funding rate and 24/7 calendar
  FX reference-rate conventions
  gold/commodity spot, futures or reference series
```

An instrument's declared asset class, venue, currency/quote asset, capability and provider mappings determine which adapters and analyses apply; a single `type` flag alone cannot capture all market rules. For example, BIST equity fundamentals do not carry over to BTC/USDT. Shared mathematics should be reused where its assumptions remain valid; incompatible market specifics are explicit policies/adapters. All markets still obey provenance, historical visibility and immutable snapshot rules.

---

## 36. Success Criteria

### Implemented local price publication

The bounded snapshot path archives source captures, writes accepted canonical prices
as Parquet, read-verifies artifact hashes/sizes, and transactionally publishes immutable
PostgreSQL metadata. Rejected attempts retain available captures and dated diagnostics.
Publication acceptance never grants point-in-time eligibility. The filesystem artifact
adapter is local/test infrastructure, not a provisioned shared object store. Reference
registry persistence and verified sessions/adjustments/publication remain pending.
See [research commands and tested protocol](DETERMINISTIC_RESEARCH.md).

The data architecture is successful if:

- a financial research result can be traced through committed evidence to exact source captures or legally permitted source references;
- historical decisions use only information eligible under their recorded point-in-time policy;
- both contributors can access the **same immutable published snapshots** and shared run history without overwriting one another;
- published PostgreSQL manifests resolve to authorized, hash-checked private artifacts, including after retries or failures;
- a provider can be changed without rewriting analytics or silently changing data semantics;
- new BIST instruments use the same generic analysis code and future asset classes extend through declared capabilities and market policies;
- KAP, macro, news and transcript context remain source- and time-aware, including in RAG;
- training datasets and model artifacts are traceable but not confused with historical market facts;
- provider limits, uncertain data and source licensing are visible rather than hidden.

This is a **design target**, not a claim that the storage, pipelines, remote infrastructure or model training have already been implemented.

---

## Phase 3 acquisition implementation (2026-11-17)

The daily price pipeline is implemented in `domain/prices.py`, `application/acquisition.py`
and `data/{providers,yahoo,normalization,validation}.py`. Providers are configured as an
ordered tuple passed to `acquire`; capabilities and a single alias spanning the entire
exclusive request range must match. Split alias periods must be requested separately.
Retries are bounded (0–3), timeout is passed to the SDK, and backoff is bounded.
The SDK can perform several HTTP calls per fetch; this is a per-request timeout,
not a hard wall-clock deadline. Failed and rejected captures remain in attempt records.
Fallback selects one whole compatible response; it never stitches providers together.

`Capture` retains immutable JSON bytes of the **library response**, provider metadata,
source/library/adapter versions, request parameters, fetched time and SHA-256. These are
not original Yahoo HTTP bytes. The local publication path persists captures and
diagnostics before committing PostgreSQL snapshot metadata; see the operational guide.

Yahoo `auto_adjust=False`, `back_adjust=False`, `repair=False`, `actions=True` and
`keepna=True` are explicit. Adj Close stays in capture and is never substituted for
OHLC. The canonical basis is provider split-adjusted, dividend-exclusive, latest-vintage;
HARNS does not reconstruct original traded prices or validate all rights/bonus events.
Corporate-action fields retain missing versus zero. Index activity is not labeled shares.

Successful acquisition is **not research readiness**. The versioned BIST scheduled-session
reference covers 2024–2026. Session labels are retained, bar-end timestamp and known_at
remain unknown, exceptional closures are unverified, and historical visibility fails
closed. Validation uses explicit expected session dates; no weekday heuristic or forward
filling is used. Current back-adjustments may embed later events.
Do not use these outputs for point-in-time signals or claim independently verified
corporate-action correctness. `PriceBar.visible` additionally requires explicit adjustment
verification and established observation/publication instants; acquisition never grants it.

Live checks on 2026-11-17 retrieved five bars each for configurable examples THYAO.IS
and XU100.IS, covering 2026-11-02 through 2026-11-06 (exclusive end 2026-11-07).
This verifies those requests only, not full BIST coverage or real-time availability.

### Source investigation

- [yfinance history implementation](https://github.com/ranaroussi/yfinance/blob/main/yfinance/scrapers/history.py)
  and installed 1.8.0 confirm adjustment defaults, actions and exclusive end dates.
  [Project usage notice](https://github.com/ranaroussi/yfinance#readme) distinguishes
  Apache-licensed code from Yahoo data rights and describes personal research usage.
  Shared storage/redistribution needs a separate rights review; live data is not committed.
- [daily_stock_analysis Yahoo adapter](https://github.com/ZhuLinsen/daily_stock_analysis/blob/main/data_provider/yfinance_fetcher.py)
  (MIT) informed bounded retries and format checks; its symbol guessing and multi-source
  merges were not adopted. [OpenBB fetcher](https://github.com/OpenBB-finance/OpenBB/blob/develop/openbb_platform/core/openbb_core/provider/abstract/fetcher.py)
  (Apache-2.0) informed the transport/transform boundary. No code was copied and neither
  framework is installed. Attempts to retrieve relevant upstream test modules returned
  unavailable/404 responses; HARNS adapter and simulator tests provide local evidence.
- [Twelve Data XIST coverage](https://twelvedata.com/exchanges/XIST?group=reference)
  confirms a genuine alternative candidate. Credentials, entitlement, adjustment policy
  and permitted historical access remain unverified, so no adapter or live fallback is
  claimed. [BIST historical data](https://www.borsaistanbul.com/piyasa-verileri) directs
  users to its datastore; access and licensing need review before integration.
- [KAP distribution service](https://www.kap.org.tr/tr/api/about/content-file/8a019492945fbe080194b26d8bed4873)
  describes subscriber API keys and IP authorization. Obtain legitimate access first;
  no undocumented endpoints or scraping were implemented.
- [TCMB EVDS Python guide](https://evds2.tcmb.gov.tr/help/videos/User_Guide_to_Access_EVDS_Data_by_Using_Python.pdf)
  documents API-key access. [Current EVDS terms](https://evds3.tcmb.gov.tr/igmevdsms-dis/documents/showDocument?docId=21)
  must be checked with credentials and current service configuration before an adapter.
  Vintage/revision and publication timing remain separate requirements.
- Official index membership synchronization, news and transcripts remain deferred.
  No verified membership source or licensed text corpus was introduced.

## Phase 3 hardening and cohort coverage review (2026-11-17)

The cohort was read locally from page 3 of `Engineering Economics Project_2026_CSE-481.pdf`.
The document does not mandate a single historical price range. This review selected
`[2021-01-01, 2026-11-17)` for a five-year coverage probe; it is not a course requirement.
The separate six-stock trading challenge specifies a different 2025–2026 window and was
not used to redefine the 30-stock cohort. The cohort is not official historical index membership.

All 31 configured Yahoo symbols (30 equities plus XU100) returned source responses.
All had 1,469 date labels, with identical date sets, spanning 2021-01-04 to 2026-11-16.
No symbol was unavailable in that audit, and no response had a truncated start/end range
relative to its peers. This does not verify an official trading calendar or predecessor identity.
In particular, TRALT's returned earlier history is not independent evidence of a historical
alias or unchanged legal listing. Historical identity reconciliation remains required.

Nine equity responses passed the whole-response pipeline. Twenty-one equities and XU100
were rejected for missing OHLC, as detailed below. These are source-quality failures, not
missing tickers. No null row was removed or filled to make a response pass. A later ASELS
CLI check encountered one transport timeout, retried, then reported the dated missing-OHLC
rejection. A separate XU100 short-window check (November 2–6) passed with five bars.

| Symbol | Source rows with non-null OHLC | Missing OHLC dates | Whole-response result |
|---|---:|---|---|
| ASELS.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| TUPRS.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| BIMAS.IS | 1469 / 1469 | None observed | Accepted with warnings |
| THYAO.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| AKBNK.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| KCHOL.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| EREGL.IS | 1469 / 1469 | None observed | Accepted with warnings |
| TCELL.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| CCOLA.IS | 1469 / 1469 | None observed | Accepted with warnings |
| MGROS.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| SASA.IS | 1469 / 1469 | None observed | Accepted with warnings |
| TRALT.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| FROTO.IS | 1469 / 1469 | None observed | Accepted with warnings |
| ENKAI.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| PGSUS.IS | 1469 / 1469 | None observed | Accepted with warnings |
| MPARK.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| EKGYO.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| GUBRF.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| TURSG.IS | 1469 / 1469 | None observed | Accepted with warnings |
| ENJSA.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| TTKOM.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| OYAKC.IS | 1469 / 1469 | None observed | Accepted with warnings |
| AKSEN.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| ISMEN.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| ARCLK.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| ECILC.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| MAVI.IS | 1469 / 1469 | None observed | Accepted with warnings |
| PETKM.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| TOASO.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| KRDMD.IS | 1468 / 1469 | 2024-04-09 | Rejected |
| XU100.IS | 1465 / 1469 | 2021-04-02, 2023-12-25, 2024-12-25, 2025-12-25 | Rejected |

Non-null OHLC counts alone are not a financial-correctness certification. Without an
official schedule, we cannot determine whether each null label represents a missing
session, an erroneous label, a suspension or another source defect, nor certify absent
sessions not returned at all. The four XU100 null dates are particularly suspicious and
must not be treated as verified nontrading days. Raw captures and audit output remain in
ignored `tmp/`; only this summary is versioned.

Hardening preserves structured diagnostics on rejected attempts, exposes dated errors
in CLI JSON, rejects malformed row/label shapes safely, distinguishes source unavailability
from retryable rate limits, and handles the SDK's specific deprecated raise_errors warning
without changing global SDK configuration. Unknown asset types and index/equity unit
mismatches fail. Numeric source capture uses 15 decimal places rather than pandas' default
10. Price units and volume units remain separate; original tick-level precision and
independent split-volume correctness are not certified. Adapter, normalization and
validation versions are now 2; capture serialization remains labeled library-response JSON.

The yfinance [adjustment documentation](https://ranaroussi.github.io/yfinance/advanced/price_adjustment.html)
confirms that auto_adjust=False still returns split-adjusted OHLC, not original traded
prices, alongside dividend-adjusted Adj Close. HARNS never substitutes Adj Close or adds
dividends. Latest-vintage split adjustments, bonus/rights treatment, original publication
timing, index variant and original share-volume basis are still not independently verified.
No historical signal eligibility is granted. Visibility rejects naive or temporally
impossible observation/publication times; completeness and calendar warnings remain.

Before research-ready publication, verify exceptional closures, dated aliases,
corporate-action factors and availability evidence, and permitted source retention/redistribution.
Local publication preserves failed captures/diagnostics and never grants historical eligibility.

## Missing-OHLC source feasibility and quarantine

On 18 November 2026, narrow and full-period Yahoo requests both returned null OHLC for
MGROS on 9 April 2024 and XU100 on 25 December 2024/2025. Direct Yahoo chart quote arrays
also contained null values on those dates. This identifies an upstream data gap rather
than a normalization/window-selection defect; it does not establish the missing prices.
These are scheduled sessions in the pinned calendar.

Yahoo [price repair](https://ranaroussi.github.io/yfinance/advanced/price_repair.html)
can reconstruct bars from finer intervals and admits false positives. HARNS keeps
`repair=False`. Borsa İstanbul provides [data access information](https://www.borsaistanbul.com/en/data)
and [historical data sales](https://www.borsaistanbul.com/en/data/historical-data-sales);
its [reuse terms](https://www.borsaistanbul.com/en/copyright-and-disclaimer-notice)
require review before ingestion. İş Yatırım's
[historical-price page](https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/Tarihsel-Fiyat-Bilgileri.aspx)
attributes data to Matriks. Automated reuse permission and compatible complete OHLC
semantics are not established. No additional provider or cross-source fill is implemented.

An explicit quarantine operation can derive valid-row prices from an archived
missing-OHLC rejection. It preserves the exact raw artifact and rejected parent, requires
archived expected currency, fully validates retained bars, and records each excluded
scheduled date/zero-based source position/missing field. Invalid labels, retained values,
market semantics or excluded non-sessions block publication. The derivative is separate,
versioned provenance, never a repaired source claim. Strict eligibility remains false.
Research keeps the full calendar and excludes affected windows. See
[commands and limits](DETERMINISTIC_RESEARCH.md#explicit-missing-ohlc-quarantine).
