# HARNS — Data and Provenance

This contract owns source identity, time semantics, provider fallback and immutable
publication. The [data dictionary](data-dictionary.md) defines field units and the
[historical data validation record](validation-evidence.md) documents historical eligibility.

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

Analytics and scenarios consume published snapshots; application orchestration requests acquisition separately. See [module ownership](../../architecture/system.md#module-boundaries).

---

## 4. Initial Data Sources

The daily price adapter accepts BIST equities and indices. It captures the labeled
library response, request, fetch time and adapter identity. The application validates
the identity, units and scheduled dates before publication.
[Yahoo adapter](../../../src/harns/data/yahoo.py) · [BIST bulletin comparison](bist-bulletins.md)

KAP filings, issuer transcriptions, central-bank FX and policy records, inflation,
news and speech carry source-specific units and time constraints. Access to a document
establishes neither historical availability nor permission to redistribute it.
[Disclosures](disclosure-evidence.md) · [Issuer measures](issuer-metrics.md) · [Macro](macro-context.md) · [Context ingestion](context-ingestion.md)

Local validation of retained Yahoo-format equity CSVs checks the original columns,
session grid and numeric consistency. The distinct Adj Close column is never
substituted for Close. Archive provenance, identity, rights and basis review are
operator inputs. Missing action and availability metadata remain unknown. The
desktop market-window operation supports the separately sourced 2022 XIST
schedule for wholly contained windows. It retains the exact calendar for replay.

## 6. Canonical Instrument Identity

Use the [Instrument definition](../../architecture/domain-model.md#3-instrument): one venue-specific listing or pair has a stable internal `instrument_id`. Provider symbols are dated aliases, never primary keys.

Mapping records preserve provider, alias, effective interval, source and availability metadata. Within a provider and effective interval, an alias must resolve unambiguously; ambiguous or missing mappings block acquisition for the affected instrument. Symbol changes preserve identity only when they describe the same listing; mergers or replacements require explicit mapping decisions.

### Implemented identity operations

`harns.domain.instruments.InstrumentRegistry` registers instrument identities and dated aliases in memory. Internal UUIDs identify listings; issuer UUIDs are separate and issuer names never deduplicate records. Registration links only through a supplied existing ID or a matching evidenced ISIN plus venue. Quote asset, asset class and conflicting optional identity attributes must agree. Missing optional attributes can be enriched. Venue and quote/base asset codes are uppercase; provider aliases are case-sensitive and must be normalized by their source adapter.

Each operation supplies a stable request key and source/availability/ingestion metadata. Retrying the same request returns its original result; reusing its key with different content fails. Different methods can link by ISIN+venue; without shared reliable identifiers, an overlapping ticker/provider alias produces an explicit conflict requiring an existing-ID resolution. Disjoint records without shared identifiers cannot be reliably recognized as duplicates; callers must reconcile those identities before registration. No fuzzy name matching or automatic issuer merging is performed.

ISIN syntax and checksum follow [ANNA's identifier structure](https://anna-web.org/identifiers/); validation does not prove allocation or listing identity. Only supply identifiers backed by source evidence. Tests use invented, checksum-valid codes and make no allocation claims.

Ticker assignments are scoped by venue; provider aliases by provider. Effective intervals are half-open `[start, end)`, with an optional unbounded end. Overlapping mappings to different instruments fail. Explicit alias replacement requires the expected instrument revision and appends an immutable record, preserving earlier mappings and their provenance. Ticker renames close the old assignment and add the new one in that same replacement. Public-knowledge and optional possession cutoffs select visible records; ambiguous historical evidence fails rather than choosing arbitrarily. No live source, durable persistence, or automatic corporate-action reconciliation is implemented.

---

## 8. Universe

Freeze a dated membership revision and sector mapping before evaluating the study.
Retain the effective period, source, inclusion rules and exclusions. A later index
membership check cannot establish an earlier constituent set.
The [frozen configuration](../../../src/harns/domain/course_cohort.py) binds the following
transcribed pairs. See [frozen research cohort selection](../research/evaluation/cohort-and-index.md)
for freezing a selection and recording peer exclusions.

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

### Implemented universe operations

`harns.domain.universes.UniverseCatalog` creates named `SYSTEM` or `CUSTOM` definitions with stable UUIDs and optional immutable text metadata. A definition alone has **unknown membership**, not an invented empty index. An explicit empty update establishes an evidenced empty set. Creation keys make retries idempotent; names are display labels, not identities.

- `set_custom_members` accepts a full `frozenset` of instrument IDs; additions and removals produce a new dated set without duplicates. Every ID must already exist in the registry. One instrument may belong to any number of universes.
- `rename_custom` preserves identity. `archive_custom` is the supported deletion behavior: ordinary listings hide the universe and further edits fail, while history, snapshots and historical reads remain available. System universes reject these custom operations.
- `synchronize` is a separate **trusted integration operation** for system universes. It validates membership IDs, provenance, dates, revision expectations and corrections using the same internal rules. It does not fetch, authenticate or verify a real index source. No automatic synchronization is operational.

`MembershipChange` records an effective **date**, complete membership, source reference, timezone-aware `known_at`/`ingested_at`, request key and optional correction target/reason. A set applies from its inclusive effective date until the next effective boundary, exclusively. The most recent visible correction at each boundary wins. A future announced change therefore does not alter today's membership. An older boundary received later is inserted by effective date without replacing newer boundaries; its historical availability must be evidenced, and ingestion times cannot be backdated.

`membership_at(universe_id, on, known_by=..., ingested_by=...)` separates the date being researched from what was known and possessed. Omitting cutoffs asks for the latest corrected history, **not** a point-in-time result. An ingestion cutoff additionally requires a knowledge cutoff. No visible membership raises `NotFound`; it is never converted to an empty universe. Current membership uses this same operation with a caller-supplied current date and appropriate cutoff. Domain code does not read the clock or assume exchange session times.

Updates require `expected_head` (the value of `catalog.head(id)`, initially `None`) to reject stale edits. Retrying the same request key/content returns its original revision even after later changes; changed content under that key conflicts. A repeated full set at the same effective date produces no new revision. A changed set at an existing boundary requires `supersedes` pointing to its latest revision and a nonempty reason. The correction appends history and cannot predate the target's availability. Correcting one boundary leaves later boundaries unchanged. Relocating/removing an erroneous effective boundary is not implemented; it requires a deliberate reconciliation extension rather than silently rewriting dates.

`freeze` requires an explicit knowledge cutoff and captures the universe label/metadata, selected membership revision, effective date, visibility cutoffs and exact immutable instrument records. `get_snapshot` retrieves that same selection despite later corrections, alias changes, renaming or archiving. These are **in-memory research selections**, not durable `DatasetSnapshot` publications or implemented `ResearchRun` records.

The in-memory catalog owns these revision and lookup semantics. The
[frozen cohort publisher](../../../src/harns/application/course_cohort.py) persists
the named frozen selection as a separate artifact.

## 9. Classification

Use versioned sector/taxonomy mappings outside generic formulas. Each mapping identifies the instrument, taxonomy/version, sector/industry, effective interval and source; historical knowledge follows [time policy](#15-time-semantics).

The initial labels are the simplified frozen classification labels in [Universe](#8-universe), not an inferred international taxonomy. Several labels have only one instrument. Do not merge sectors or import extra banking peers from illustrative illustrative examples silently. An approved peer extension needs a new documented research configuration. Insufficient peers produce a warning or an inconclusive result under the scenario policy.

---

## 10. Canonical Market Bar

A daily `PriceBar` binds OHLC to an instrument, session date, timezone, currency
and price basis. Volume has its own unit and may be absent. Dividend and split fields
distinguish missing values from zero. The snapshot manifest binds the source capture
and normalized artifact. [Price types](../../../src/harns/domain/prices.py) · [Manifest](../../../src/harns/application/snapshots.py)

The BIST calendar supplies scheduled full and half sessions. The Yahoo label identifies
a session date. A bar with unknown completion or availability time keeps `timestamp`
or `known_at` unset. `PriceBar.visible` requires verified adjustments and both
instants in order at or before the decision cutoff. Missing scheduled observations
stay visible in exclusions. [Scheduled calendar sources](../research/commands.md#scheduled-calendar-sources)

## 11. Corporate Actions and Return Policy

Yahoo acquisition requests actions and retains missing rows with automatic adjustment,
back adjustment and repair disabled. OHLC uses the provider's latest split-adjusted,
dividend-exclusive basis. Adjusted Close is never substituted. Quote and index points
have distinct units. A latest-vintage adjustment can incorporate information unavailable
at the decision time. [Acquisition](../../../src/harns/application/acquisition.py) · [Source adapter](../../../src/harns/data/yahoo.py)

## 12. Fundamental Data

Preserve filing, issuer, reporting period, accounting scope, currency, units and
the evidence for comparability. A reporting period end alone cannot establish
availability. [KAP observations](disclosure-evidence.md) · [Issuer metrics](issuer-metrics.md)

## 13. Macro Data

An exchange-rate fixing, effective policy rate and published CPI change use different
units and clocks. Strict admission requires verified release and vintage evidence.
[Macro inputs and selection](macro-context.md)

## 14. Context Item

Keep text or cue excerpts linked to the captured document and their offsets, with
speaker, publication and approval evidence where available. An excerpt establishes
what a source said. Its financial claims require independent support.
[Context ingestion](context-ingestion.md)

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

**Public-information replay reconstructs historical visibility:** reconstruct information publicly available at the historical decision time using evidenced publication/availability. Later ingestion is allowed when the original historical version and its availability can be established.

**HARNS possession replay** additionally requires that HARNS had ingested the particular version by the decision time. It cannot claim HARNS possessed data before the system acquired it.

For every simulated decision T, signal generation may use only information with `known_at <= T`; possession replay also requires `ingested_at <= T`. Apply this per decision, not just once at the end of a backtest. Pin the selected visibility policy/version in the run.

Outcome evaluation may read later prices/actions after T to measure a declared horizon, subject to the evaluation dataset cutoff. Those values and derived outcome labels must never be exposed to signal generation, feature selection at T, or historical agent memory. A run distinguishes decision cutoff(s) from outcome-evaluation coverage.

### Unknown publication time

Keep the timestamp at the precision the source establishes. Unknown release time
remains unknown. A descriptive workflow may record an explicit availability
assumption alongside the source timestamp. Strict visibility requires evidence
for the selected cutoff. [Disclosure clocks](disclosure-evidence.md#evidence-contract)

### Revisions

Retain earlier versions; do not overwrite them. For a fact at T, select the latest version evidenced as available by T, recording its source and revision identity. Publication/availability of a correction belongs to the correction, not to the original release.

A newly downloaded revised value with only the original release date is not an original vintage. Exclude it from strict historical use unless a defensible version/availability record exists; disclose the coverage gap. No full vintage-data platform is required initially.

Apply these rules where relevant to fundamentals, macro, context, corporate actions, instrument mappings, universe membership and classifications. Distinguish the fixed fixed-cohort selection assumption from evidence of historical index membership.

---

## 17. Raw Artifacts and Source Capture

Retain exact input bytes with their source identity, request, retrieval time and
digest. For Yahoo, these are bytes of the serialized library response. For a
local filing import, they are bytes of the supplied document. Normalized data and
derived reports keep references to the input artifacts. [SQLite workspace](sqlite-workspace.md)

## 24. Dataset Snapshot and Manifest

Each published price manifest binds its snapshot and attempt UUIDs, instrument
identity, symbol, capture reference, optional price artifact and row count. Details
record acquisition parameters, source and adapter versions, units, price basis,
diagnostics and available calendar or derivation metadata. A rejected capture can
have a manifest with no usable price artifact. Research pins concrete snapshot IDs.
[Manifest and publisher](../../../src/harns/application/snapshots.py)

### Publication Protocol

Retain and read-verify the capture, any rejected attempts' retained captures and
the normalized price artifact when available. Then publish their references in
SQLite. An interruption before metadata commit can leave an unreferenced file.
An unchanged publication attempt can be retried. A deliberate refetch gets a new
attempt and snapshot. [Storage integrity](sqlite-workspace.md#transaction-and-integrity-boundaries)

## 26. Data Quality

Validate the instrument, units, timestamps, OHLC relationships, adjustment basis and
session coverage before admitting prices. A capture with missing OHLC can yield a
separate quarantine derivative. It references the rejected parent, identifies each
excluded source row and leaves the gap in the research calendar. Strict eligibility
stays false. [Quarantine command](../research/commands.md#explicit-missing-ohlc-quarantine)

## 27. Provider Failure

Acquisition checks provider capabilities and requires a single dated alias covering
the requested interval. Retryable transport failures have bounded retries and backoff.
Fallback selects an entire compatible response. Captures and diagnostics remain tied
to their attempts. [Acquisition policy](../../../src/harns/application/acquisition.py)

## 28. Source Reliability

Preserve authorship, release evidence, revisions and original source references.
A matching digest verifies byte integrity. Source approval, temporal eligibility
and the truth of a claim require their own evidence.

## 29. News and Transcript Ingestion

The [context import and selection contract](context-ingestion.md) owns the local
formats, retrieval filters, cutoff rules and distinction between observed claims
and committed evidence.
