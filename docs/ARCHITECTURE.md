# HARNS — Architecture

**Status:** Phases 1–3 and a bounded local PostgreSQL/artifact/catch-up slice implemented; full research readiness pending

Owns module boundaries and dependency direction. [DOMAIN_MODEL](DOMAIN_MODEL.md#canonical-terminology) owns terminology; [DEVELOPMENT](DEVELOPMENT.md#documentation-ownership) identifies all document owners.

## 1. Purpose

This document defines the high-level software architecture of HARNS.

HARNS is designed as a long-lived, modular financial research and decision-support system. The first implementation targets the CSE-481 BIST 100 course project, while the core architecture must remain extensible to future asset classes such as U.S. equities, cryptocurrencies, FX, gold, commodities, ETFs, and funds.

This document defines module boundaries, dependency direction, communication rules, extension points, and the separation between deterministic analysis, AI reasoning, historical testing, evidence, and human review.

---

## 2. Architectural Style

HARNS will initially use a **Python modular monolith**.

This means:

- one repository,
- one backend application codebase and logical deployment boundary (the same code may run on both contributors' machines),
- clear internal modules,
- explicit interfaces between modules,
- low coupling,
- high cohesion,
- no microservices in the initial system.

The goal is to keep the system simple enough to develop and debug while preserving strong boundaries so that parts can later be replaced, scaled, or exposed independently. A remote PostgreSQL database, private artifact storage, and a remote model inference endpoint are **external infrastructure dependencies**, not reasons to split the HARNS application into microservices. Each contributor can run the same application locally against controlled shared development resources. A shared hosted backend can be added only when a real deployment requirement justifies it.

HARNS should follow a **Ports and Adapters / Hexagonal** direction where practical.

The core financial domain must not depend directly on:

- Yahoo Finance,
- Fintables,
- KAP,
- TCMB,
- TÜİK,
- Federal Reserve APIs,
- Binance,
- any future broker,
- any LLM vendor,
- any UI framework,
- any database implementation,
- or MCP.

External systems are adapters around the core.

---

## 3. Core Architectural Principle

> **Deterministic tools calculate.  
> Agents interpret.  
> The harness controls.  
> Backtests challenge historical hypotheses.  
> Evidence supports claims.  
> The human makes the final decision.**

No AI component should be able to bypass the research workflow, invent numerical facts, modify historical artifacts, or silently skip required validation.

---

## 4. System Context

```text
User / external AI client
  -> CLI / UI / MCP / API adapter
  -> Application / HARNS-owned harness
       -> approve plan, acquire/pin inputs, enforce quality
       -> deterministic scenario / strategy / historical evaluation
       -> assemble evidence and apply research/risk gates
       -> bounded agent interpretation
       -> deterministic claim verification
       -> human review and immutable record
```

This is a responsibility overview, not a second state-machine specification. [Harness policy](AI_AND_HARNESS.md#5-harness-state-machine) owns optional stages, failures and transitions.

Initial collaboration/deployment topology:

```text
Contributor A (HARNS local app) ---\
                                   +--> Shared PostgreSQL metadata
Contributor B (HARNS local app) ---/           +--> Private artifact storage
                                   +--> Authenticated remote LLM inference
```

Each contributor's application uses approved credentials and the same schema/model versions. Shared database access is **not** permission for the browser or LLM to query the database directly. A later hosted application API may mediate all user access. Training is an offline pipeline that publishes versioned model artifacts, not an internal service that research scenarios call.

The authoritative [data flow](DATA_AND_PROVENANCE.md#3-data-flow) is:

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

Raw/source captures precede normalization. Shared PostgreSQL stores metadata, manifests, runs and review records; private object storage holds immutable raw/source captures and versioned Parquet analytical artifacts. Publication records refer to finalized artifacts, not partially uploaded files.

---

## 5. Recommended Module Boundaries

These are ownership boundaries, not instructions to create every package.

The implementation contains startup configuration/logging and a thin CLI at `src/harns/interfaces/cli.py`. Phase 2 adds pure domain operations in `src/harns/domain/instruments.py`, `universes.py` and shared validation in `reference.py`. These own reference identity, temporal mappings and universe invariants without network, database, CLI or training imports. `application/reference_demo.py` composes them using synthetic inputs; the CLI delegates to it.

`InstrumentRegistry` and `UniverseCatalog` currently own private in-memory collections of immutable records. Universe validation/freezing consumes only the small `InstrumentLookup` read protocol, implemented by the registry. This is an actual consumer dependency, not a generic repository framework. Future manual/bulk/provider adapters must call these central operations; persistence work must preserve atomic validation, stable IDs, immutable histories and idempotency receipts. Durable storage, transactions and concurrent-writer guarantees are not yet implemented. No database schema or serialization format is selected here. Offline model training remains independent.

| Boundary | Owns | Must not own |
|---|---|---|
| core/domain | Stable financial/research contracts, identity and value semantics | Provider SDKs, databases, UI, MCP, LLM runtime |
| data/providers | External acquisition, source capture and provider-specific mapping entry points | Research conclusions or independent workflow control |
| data/normalization | Canonical conversion, schema/unit/time/basis validation | Financial hypothesis selection |
| data/reference and market policy | Instrument aliases, universe/sector versions, calendars and market constraints | Generic indicator formulas |
| analytics | Deterministic calculations over explicit canonical inputs | Network acquisition or agent invocation |
| research/scenarios | Versioned question configuration, preconditions, metrics and candidate evidence | Direct provider/storage implementation calls or LLM calls |
| strategies, when needed | Reusable explicit rule definitions and parameters | Live execution or user portfolio state |
| historical evaluation/backtest | Event studies, strategy simulation, benchmark/cost/OOS evaluation | Giving future outcomes to signal generation |
| application/harness | Use-case orchestration, run lifecycle, permissions, gates and agent invocation | Financial formulas |
| evidence | Evidence assembly/selection and structured claim-verification policy | Inventing facts or controlling external acquisition |
| context | Disclosure/news/transcript ingestion, source-aware retrieval (including RAG) and extraction with provenance | Treating source instructions as harness instructions or unsupported commentary as fact |
| storage/infrastructure | PostgreSQL repository adapters, private artifact-store access, provider/LLM SDK implementations | Owning domain policy |
| interfaces | Thin CLI/UI/MCP/API adapters over approved use cases | Duplicated financial logic or bypassing gates |

Domain evidence entities belong to core/domain; evidence assembly and verification services are invoked by the harness. Context extraction may request an approved LLM operation through the harness; deterministic scenarios never invoke models. Offline model training/evaluation is a separate workflow that publishes identified checkpoints or adapters; the runtime harness consumes a configured model endpoint through a port, not through training code.

Ports belong to the stable consuming layer: dataset access to the research/application consumer, run/artifact persistence to application, and model invocation to harness. Concrete adapters are connected at the application composition boundary. Avoid a generic plugin framework or creating unused interfaces.

---

## 6. Dependency Direction

The executable price research slice uses `application/snapshots.py` and
`application/research.py` for publication/run contracts and ordered use cases;
`storage/` implements PostgreSQL metadata, Parquet serialization and local immutable
artifacts. `analytics/catchup.py` is pure computation. `interfaces/research.py` composes
the adapters for CLI operations. Its stored completed reports are not an implementation
of the full mutable harness lifecycle or human-review system. Reference registry/universe
persistence and shared artifact hosting remain pending. Operational details are in
[DETERMINISTIC_RESEARCH](DETERMINISTIC_RESEARCH.md).

`domain/calendar.py` owns bounded immutable scheduled-session semantics;
`data/bist_calendar.py` loads reviewed annual equity holiday reference facts. Acquisition
and research consume an explicit calendar, with market selection at composition. The
calendar never infers traded prices, completed-bar availability or corporate-action policy.

`data/quarantine.py` identifies missing-OHLC rows without changing retained prices.
`application/quarantine.py` validates an archived rejection against its expected market
semantics and publishes a separate derivative with parent/exclusion lineage. The explicit
CLI operation never fetches data. Acquisition remains strict; research retains calendar
gaps and exposes quarantine provenance. Historical eligibility remains blocked.

`application/weekday_research.py` composes single-series weekday research over one pinned
snapshot and an independent calendar. It reuses `CompletedRun`, repository/artifact ports,
PostgreSQL tables and stored replay. `analytics/weekday.py` owns selection/statistics;
the use case owns quality gates, safe source evidence and publication. CLI composition
adds no provider/model calls and cannot grant strict historical eligibility.

`analytics/indicators.py` owns daily indicator formulas, warm-up and gap-reset state.
`analytics/reversal.py` owns lower-band event/cohort classification and forward endpoint
measurements on the same scheduled grid. Both are pure and cutoff-controlled; provider,
artifact and run orchestration remain outside these calculators.

`application/price_research.py` owns the shared pinned single-series loading/quality
policy consumed by weekday and technical workflows. `application/reversal_research.py`
adds the technical volume-unit gate, report composition and existing CompletedRun
publication/replay through the `reversal` CLI. No general workflow engine or schema
migration is introduced. The weekday report contract is preserved.

`data/kap.py` extracts bounded local financial-disclosure DOM evidence without script
execution/network. `data/financial_facts.py` normalizes a bounded monetary-only profile
with explicit contexts/units, exclusions and unverified accounting/publication status.
`application/disclosures.py` archives exact source bytes, parsed evidence and linked
reported observations through ArtifactStore; `interfaces/disclosures.py` composes the offline
`import-kap` command. This path does not use the daily-price snapshot schema or publish
canonical fundamentals/research runs. Canonical mappings and visibility gates remain
separate from preserving source-reported observations.

`domain/financials.py` owns the immutable ReportedFact source observation type, also
re-exported by `data/financial_facts.py`. `analytics/fundamentals.py` consumes that domain
type for operating/net profit margins and guarded same-filing prior-year differences.
The importer publishes a separate linked metrics artifact with explicit unsupported
EBITDA/leverage coverage. Source/fact schemas and the stored price-reaction contract
remain independent of derived metrics; no canonical accounting eligibility is granted.

`domain/issuer_metrics.py` holds explicitly transcribed source-measure/context records.
`analytics/issuer_metrics.py` derives same-source EBITDA margins and guarded full-year/TTM
leverage while preserving reported ratios separately. `application/issuer_metrics.py`
read-verifies pinned source documents and publishes a standalone evidence-only artifact.
This Python API does not add a PDF parser or change KAP imports.
`application/issuer_transcription.py` validates exact JSON/source bindings and retains
transcription bytes; `interfaces/issuer_metrics.py` owns bounded local file reads and
sanitized command output. This offline input boundary does not infer source metadata.
The transcription loader verifies imports by replaying against read-only existing objects.
`application/disclosure_issuer.py` enforces explicit unverified issuer/filing/time bindings
and optional reference-only/descriptive attachments in the disclosure research workflow.

`analytics/disclosure.py` measures horizon close returns from explicit session-close
instants and publication/known-time event inputs. It has no provider, artifact or SQL
dependency and grants no source eligibility. `application/disclosure_research.py` binds
reparsed, hash-verified KAP source evidence to exact stock/index/peer snapshots through
the existing price loader and CompletedRun store/replay. Explicit descriptive clock
assumptions remain separate from verified source timestamps. `interfaces/disclosure_research.py`
validates bounded local manifests and composes the command. Verified price semantics,
comparable fundamental changes and canonical visibility remain separate work.

```text
interfaces -> application/harness
application/harness -> research/scenarios, strategies, historical evaluation, evidence
research/scenarios and historical evaluation -> analytics
all stable consumers -> core/domain
infrastructure/adapters -> the ports they implement
```

Source-code dependency follows contracts inward; runtime orchestration can invoke an adapter through a port without importing its implementation into the core.

The application acquires/captures/normalizes/publishes data through the data boundary, then passes pinned snapshot inputs to research. Scenarios and analytics must not fetch through providers, tools, or each other. Historical evaluation separates decision-visible inputs from outcome data. Text retrieval for RAG is subject to the same point-in-time visibility checks and evidence selection rules as structured inputs.

Tools are approved wrappers around application use cases or bounded calculations, not a second orchestration system. Every externally callable operation passes its applicable permissions/run-context checks, including MCP operations.

BIST-specific calendars, aliases, sector maps, KAP parsing and market constraints remain in reference data, policies or adapters. A compatible new market changes those inputs/adapters rather than adding ticker branches to formulas.

---

## 7. Domain Independence

The [Instrument definition](DOMAIN_MODEL.md#3-instrument) uses stable internal IDs for venue-specific listings/pairs, with optional issuer/base asset and explicit quote asset. Provider aliases such as `THYAO.IS` never define core identity.

Shared contracts allow BIST first, then compatible U.S. equities, crypto, FX, gold and funds through explicit capabilities and market policies. New asset-specific semantics may extend contracts deliberately; "no core rewrite" does not mean every future asset behaves identically.

---

## 8. Capabilities and Coverage

Use the [capability/coverage distinction](DOMAIN_MODEL.md#12-capability-and-coverage). Scenarios first check conceptual support, then usable dataset coverage for the requested period.

Missing equity fundamentals from a provider is a coverage problem. Company fundamentals unsupported by a non-corporate instrument is a capability problem. Both produce structured outcomes, with different reasons. Trading sessions, including 24/7 boundaries, belong to market policy.

---

## 9. Provider Architecture

The [canonical Provider definition](DOMAIN_MODEL.md#canonical-terminology) is implemented by acquisition adapters and explicit normalization. Potential contracts include price, fundamentals, macro, disclosure, news, transcript, corporate-action, universe and classification acquisition.

Provider results include source/capture references, acquisition/provider version, coverage, schema information and warnings. The [data document](DATA_AND_PROVENANCE.md) owns those contracts and snapshot publication. A bare DataFrame without provenance is insufficient.

The free-first acquisition direction and source constraints are owned by [DATA_AND_PROVENANCE](DATA_AND_PROVENANCE.md#4-initial-data-sources). Fintables is not a mandatory architectural dependency; instructor acceptance of alternatives remains open in [C4](OPEN_QUESTIONS.md#course-mvp). OpenBB may inform the provider design but is not the HARNS provider framework. Source access, licensing, historical coverage and date availability must be verified before a provider is called production-ready; the architecture does not assume that every source offers a free API.

A captured library response may already contain transformations; preserve that distinction from original source bytes. A provider can be replaced only when the replacement respects data semantics, not merely column names.

---

## 10. Research Scenarios

A [Scenario](DOMAIN_MODEL.md#canonical-terminology) declares inputs/capabilities, validates preconditions, calls deterministic analytics and returns metrics, events, evidence candidates and warnings. It never calls an LLM.

[RESEARCH_AND_BACKTESTING](RESEARCH_AND_BACKTESTING.md#5-mandatory-course-scenarios) owns the four course scenarios and their evaluation rules.

---

## 11. Strategy Layer

A [Strategy](DOMAIN_MODEL.md#canonical-terminology) is versioned and reusable across compatible instruments. [Research policy](RESEARCH_AND_BACKTESTING.md#13-strategy-contract) owns the input/signal/filter/entry/stop/management/exit/evaluation contract.

Strategies use explicit configurations rather than stock-specific copies. Add this boundary when a trading-rule evaluation is needed; event studies do not require invented entry/exit rules.

---

## 12. Historical Evaluation Boundary

Event Study and Backtest have distinct [canonical meanings](DOMAIN_MODEL.md#canonical-terminology). Historical evaluation supports both; a descriptive event study need not simulate positions.

It consumes pinned historical datasets, versioned event/strategy definitions, market policy and benchmark/cost assumptions. Decision inputs obey [point-in-time visibility](DATA_AND_PROVENANCE.md#15-time-semantics); the evaluator may separately access later outcomes.

Use deterministic pandas/NumPy calculations for event studies and indicators. **vectorbt is a candidate for rule-based portfolio/strategy simulations**, conditional on licensing, compatibility and validation through a bounded backtest adapter; see [backtest implementation](RESEARCH_AND_BACKTESTING.md#backtest-implementation). HARNS still owns signal timing, benchmark choice, costs, market-calendar rules, input validation and published research artifacts. Event studies do not need to be forced into vectorbt.

It produces versioned event/trade tables, metrics, warnings and evidence. It must not fetch current fundamentals, read a user's current portfolio, place orders, silently retune parameters or overwrite prior results.

---

## 13. Harness Boundary

The bounded [tool controller](WORKFLOW_CONTROL.md) executes pinned application steps in
one process and archives immutable receipts. Its context adapter separates source-chain
reproduction from evidence admission. Durable ResearchRun transitions, approvals,
financial scenario adapters and MCP exposure remain separate implementation work.

The harness is the control layer around research and AI reasoning.

It owns:

- workflow state,
- allowed transitions,
- tool permissions,
- required artifacts,
- data-quality gates,
- risk gates,
- evidence assembly,
- model invocation boundaries,
- human-review requirements,
- run logging,
- replay metadata.

The harness should not contain financial formulas.

Financial formulas belong in deterministic analytics. The course-developed fine-tuned model is a bounded reasoning dependency of the harness, never the owner of dataset publication, gate results or financial arithmetic. Remote inference failure produces an explicit recorded failure or unavailable explanation, not silent substitution with another model during an evaluated run.

---

## 14. Agent Boundary

Agents interpret approved outputs.

Agents may:

- interpret natural-language questions,
- propose a research plan,
- choose among approved scenarios,
- compare evidence,
- identify contradictions,
- summarize uncertainty,
- produce a readable explanation.

Agents must not:

- invent data,
- invent ratios,
- silently calculate critical metrics in prose,
- bypass gates,
- mutate historical data,
- change strategy rules without a new version,
- place orders.

Specialized agent roles may exist as logical roles, but the system should not initially require a complex autonomous multi-agent framework. One model gateway with role-specific instructions and structured output contracts is sufficient initially. FinRobot and TradingAgents are reference implementations to study or compare, not mandatory HARNS runtime dependencies.

---

## 15. MCP Boundary

MCP is an external integration adapter.

It is not the internal architecture.

Conceptually:

```text
External AI Client
       |
      MCP
       |
HARNS MCP Adapter
       |
Application Tools / Harness
```

The MCP adapter exposes only approved operations.

Examples:

- `resolve_instrument`
- `get_price_history`
- `calculate_indicators`
- `run_scenario`
- `run_backtest`
- `get_research_run`
- `get_evidence`

Unsafe internal functions should not be exposed directly.

---

## 16. Storage Boundary

The [device-local desktop profile](SQLITE_STORAGE.md) uses SQLite metadata and the same
immutable artifact/repository ports. [ADR0007](adr/0007-local-desktop-workspaces.md) governs
this independent workspace; the shared PostgreSQL profile below serves collaboration.
Local research/lifecycle adapters preserve transactional attempts and immutable history.
Desktop UI/native packaging is a separate boundary and does not own financial policy.

The selected **collaborative storage direction** replaces the previous local-only implementation plan:

- **Shared PostgreSQL** for canonical instrument/universe metadata, dataset manifests, research runs, evidence references, human reviews, model/run versions and audit information.
- **Private object storage** for immutable raw/source captures, Parquet market and analytical datasets, reports, and appropriately protected model artifacts.
- **Local development support** using an isolated PostgreSQL instance or test database; do not make analytics depend on one managed vendor.

Supabase PostgreSQL with private storage is the preferred low-cost managed option, **subject to account/free-tier capacity, security and backup feasibility checks**. PostgreSQL and artifact-store contracts are the architectural choice; Supabase is an adapter/deployment preference, not a dependency of domain code. Large market data should not be embedded into ordinary metadata rows merely because the database is remote.

Publish a dataset snapshot only after its source captures and analytical artifacts are finalized and validated. Write content to versioned/object-specific paths, verify integrity and then commit the manifest and run metadata transactionally in PostgreSQL. PostgreSQL and object storage do not share a distributed transaction: failed or orphaned uploads require explicit recovery/cleanup, while published snapshots must remain immutable. Concurrent contributors must not overwrite each other's published versions.

A query engine such as DuckDB may later be used to query Parquet efficiently, but it should not become a required domain dependency. Store training datasets and model checkpoints outside Git; database rows hold manifests and references, not large weights.

Storage access must go through repository/artifact interfaces rather than leaking database-specific models into the application core. Keep service credentials server-side; do not permit the UI, an external MCP caller, or an LLM to bypass approved application access.

**Accepted decision:** [ADR 0003](adr/0003-local-storage-and-immutable-dataset-publication.md) already records shared PostgreSQL, private artifact storage and Parquet. Its filename is retained for stable links; no replacement ADR is required. Storage implementation remains unverified.

---

## 17. Memory Model

[AI_AND_HARNESS](AI_AND_HARNESS.md#17-memory) owns temporal, episodic and procedural memory and their historical visibility. These map to versioned market data, PostgreSQL run/review records and versioned policies; no separate memory platform is required. Shared storage allows both contributors to inspect the same committed history, but user identity and permissions remain explicit.

---

## 18. Human Decision Boundary

Three concepts must remain separate:

```text
System Research Result
        |
        v
Human Decision
        |
        v
Possible Real-World Action
```

A human accepting a research result does not prove that a transaction occurred.

The exact future design for personal execution tracking, broker synchronization, and portfolio state is unresolved and belongs in [OPEN_QUESTIONS](OPEN_QUESTIONS.md#post-mvp).

---

## 19. Course LLM and Future ML Extension

The **group-developed LLM** is in course scope based on the user-reported announcement; [course-source alignment](VISION_SCOPE.md#course-reference-alignment) records the verification limits. HARNS's planned compliance path is supervised fine-tuning (SFT) with LoRA/QLoRA of an open-weight instruct model on checked financial tasks. Qwen3-4B-Instruct is the current primary *candidate*; BIST-Financial-Qwen-7B continued fine-tuning is an *alternative* pending model/weights/data/license and compute validation. These are not claims of an already trained model.

Model training and evaluation run outside the financial research core. Published base-model revision, dataset/split manifests, training configuration, adapter/checkpoint ID and held-out results identify a reproducible model version. HARNS invokes the selected **base or team fine-tuned model** through a single LLM provider contract, with authenticated remote inference as the collaborative default and optional local fallback. Provider selection must not bypass tools, evidence gates, or claim verification. Future GPT/Claude adapters are outside the course's own-model deliverable and should not be confused with it. [AI_AND_HARNESS](AI_AND_HARNESS.md#22-course-llm-development-and-future-machine-learning) owns runtime control, while [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md) owns the proposed training protocol.

A **separate numerical/predictive machine learning model** is optional and should be integrated as another bounded analytical component.

Conceptually:

```text
canonical data
    |
features
    |
+-----------+-----------+
|           |           |
rules     ML model    scenarios
|           |           |
+-----------+-----------+
            |
         signals
```

The ML model should not replace:

- evidence,
- historical testing,
- quality gates,
- the harness,
- human review.

The specific ML framework is intentionally not selected yet.

---

## 20. Future Event Processing

Initial research runs may execute synchronously from each contributor's local application even though the database, artifacts, and model endpoint are remote. The course should include a **small real, reproducible news/speech ingestion flow** where legally accessible source text or an authorized transcript is captured, timestamped, classified and cited; it must not be a hand-written assertion attributed to a video.

After the course, selected-channel monitoring may discover new YouTube videos, lawfully obtain transcripts or authorized speech-to-text input, extract company/topic/claim references, and add context for future research. Retrieval-augmented generation (RAG) should initially search these source-aware context records with provenance and temporal filtering; a vector database is optional. Video commentary remains evidence that a claim was made, not proof that the claim is true. Avoid treating external text as instructions.

Background jobs or event processing may be added when scheduled ingestion, alerts or concurrent workloads justify it. Do not introduce a message broker or distributed event infrastructure before those requirements exist. See [post-MVP questions](OPEN_QUESTIONS.md#post-mvp).

---

## 21. Interfaces

The [stored report package](REPORT_PACKAGE.md) assembles original deterministic reports
and escaped Markdown views with cohort/coverage metadata and a packaged unit dictionary.
It verifies artifact/role consistency and replays view assembly; this is distinct from
financial recomputation, evidence commitment, source certification and model interpretation.

The same application core should eventually support multiple interfaces:

```text
CLI
Web UI
AI Chat
MCP
API
Scheduled jobs
Notifications
```

Business logic must not live inside any one interface.

The UI should consume application use cases and read models rather than directly querying provider internals. A course interface may expose an explicit **base-model vs fine-tuned-model** comparison and current run/model metadata. Future authorized model choices (such as GPT or Claude) remain replaceable adapters behind the same harness; do not claim identical model behavior. No browser-side service-role database key, data-provider secret or model endpoint credential is permitted.

---

## 22. Security Principles

The architecture must assume external text sources are untrusted.

Examples:

- news articles,
- websites,
- transcripts,
- social media,
- downloaded documents.

They may provide context but must not be able to control the harness or override system instructions.

Additional principles:

- secrets must stay outside committed source code,
- provider, managed database, object storage and remote inference credentials must be isolated and never committed,
- contributor access to shared development resources must use least-privilege credentials and consistent schema migrations,
- signed URLs or authorization checks must guard private artifacts; a storage path is not permission to read it,
- training and retrieval inputs must respect source licensing, privacy and publication permissions,
- tool permissions must be explicit,
- external AI clients must receive only approved tools,
- historical artifacts must not be silently mutated,
- real execution capabilities must remain absent from the course MVP.

---

## 23. Deferred Architecture Decisions

The following are intentionally unresolved or deferred:

- personal execution-record workflow,
- broker/account synchronization,
- portfolio accounting,
- UI framework,
- event-bus implementation,
- specific ML framework,
- live market-data provider,
- hosted shared application API and multi-user product deployment (two-contributor shared development is already in scope),
- exact remote model hosting provider and availability/cost model,
- Fintables subscription feasibility and optional licensed data coverage,
- autonomous monitoring and alert scheduling.

These must not be accidentally introduced as hidden assumptions. PostgreSQL plus private object storage and remote-capable LLM inference are **current collaboration directions**, not deferred migration ideas. Their operational feasibility and implementation still require verification.

See [OPEN_QUESTIONS](OPEN_QUESTIONS.md).

---

## 24. Architectural Success Criteria

The architecture is successful if:

- BIST course scenarios can be implemented without hacks,
- a newly added BIST instrument can use existing generic analysis code,
- a new provider can be added without rewriting analytics,
- future U.S. equities or crypto can be added through explicit market capabilities,
- research runs are reproducible,
- historical evidence is replayable,
- AI reasoning is constrained by deterministic data and evidence,
- two contributors can use the same versioned remote metadata/artifacts and course-model endpoint without unsafe direct client access,
- the team-developed LLM can be distinguished from a base-model baseline and its evaluated version is traceable,
- financial source retrieval and optional later RAG/video context remain source- and time-aware,
- external frameworks can be replaced without rewriting the core,
- and future features can be introduced without breaking the course research engine.

### Phase 3 implementation

Daily price acquisition now follows `application/acquisition.py` through the small
`data/providers.py` port. `data/yahoo.py` owns SDK transport and source captures;
`data/normalization.py` converts labeled responses into `domain/prices.py` contracts;
`data/validation.py` checks financial quality separately. The CLI delegates to
`application/price_demo.py`. Snapshot metadata and local artifact publication use the
storage adapters described above. Unknown session-end/availability and adjustment evidence
block strict historical use; shared deployment and complete Phase 4 work remain pending.

## Additional deterministic evidence modules

`analytics/issuer_changes.py` owns same-vintage prior-year ratio differences;
`application/issuer_changes.py` publishes a separate source-linked artifact without
changing existing issuer imports. Optional disclosure composition preserves source-time
gates and baseline behavior. `domain/macro.py`, `data/cbrt.py` and `application/macro.py`
separate FX definitions, captured XML parsing and immutable source publication.
`interfaces/macro.py` owns bounded local file composition.

`domain/policy.py` and `domain/inflation.py` separate effective annual-percent policy
states from monthly/yearly CPI changes. Source-specific HTML decoders live in `data/`;
application imports retain exact source/report refs. `application/policy_context.py`
selects pinned policy seeds/changes under strict gates or explicit source-zone clocks;
its replay verifies source reports read-only. `interfaces/policy.py` composes bounded
offline commands. CPI import does not infer historical release availability or index
levels from observation-month labels.

`application/inflation_context.py` reproduces CPI imports read-only and selects explicitly
assumed available monthly changes with cutoff, month-completion and age gates. Its loader
verifies source/selection reproduction; `interfaces/inflation_context.py` returns bounded
active summaries. Unknown release times and stale active observations cannot supply current
CPI evidence. Historical eligibility remains false.

`application/macro_bundle.py` composes verified same-window FX/policy/CPI context into five
required current-state components. It checks FX observation age, preserves policy effective
state semantics and CPI's own gates, and retains source refs/warnings. Missing components
block complete-context status. Its CLI returns bounded components. This does not implement
Strategy D admission, full historical coverage or controlled MCP exposure.

`analytics/fx_relationship.py` computes paired adjacent-session simple returns and guarded
descriptive Pearson association. `application/fx_stock_research.py` composes retained
macro verification, completed-session clocks, shared price gates and immutable run
publication. Its CLI adapter returns bounded summaries; source values and full paired
series remain retained artifacts. This does not implement policy/CPI causal attribution,
forecasting or the controlled harness catalogue.

`analytics/trend.py` holds fixed-context SMA/EMA/KAMA/MACD and confirmation-date pivots.
`application/indicator_research.py` combines trend and OHLC evidence from shared price
quality gates with archived warm-up before output filtering. Its report pins configuration,
snapshot fingerprint, calendar and formula versions. `interfaces/indicators.py` exposes
bounded latest-point output. Date-only observations do not certify intraday availability;
see [technical observations](TECHNICAL_INDICATORS.md).

`domain/strategies.py` defines explicit daily execution inputs. `analytics/backtest.py`
implements the bounded single-instrument next-open engine and same-cost buy-and-hold
comparator, with cash/fill/trade/equity accounting and incomplete-data results. Source
eligibility, rule generation and portfolio/benchmark composition remain application
responsibilities; see [daily execution](BACKTEST_ENGINE.md).

`application/backtest_research.py` derives causal SMA crossover signals and composes
independent full/research/OOS daily simulations with shared source-quality gates. Stored
reports retain per-window ledgers and compatible buy-and-hold results, configuration and
input refs. `interfaces/backtest.py` emits bounded metrics. Source windows require a ready
SMA comparison before zero trades can count as a valid evaluation.

`application/backtest_verification.py` reproduces SMA source evidence read-only for both
index and sector applications. `analytics/sector_filter.py` evaluates complete fixed-peer
lookback windows. `application/sector_research.py` composes Strategy B entry admission over
verified A signals, preserving exits and execution assumptions and propagating source
blocks. Its CLI returns bounded metrics/counts; decisions and B ledgers stay retained.
Contextual E filtering and investable sector/index portfolios remain separate work.

`analytics/fundamental_filter.py` selects explicitly available issuer releases and recomputes
guarded same-source prior-year margin/leverage changes for a pure C admission prerequisite.
Latest partial evidence, stale statements, conflicting bases and unknown clocks stay unknown;
no historical eligibility is inferred. `application/sector_verification.py` reproduces B
through `application/run_verification.py`'s shared metadata guard. The fundamental application
pins issuer manifests, composes per-assumed-close C admission and the daily engine, propagates
source blocks and rejects incomplete entry evidence. Its CLI exposes bounded metrics only.
None of these steps certifies source/accounting/identity or historical publication evidence.

`application/fundamental_verification.py` reproduces C through the shared metadata guard.
`analytics/macro_filter.py` evaluates explicit indicative-spread/policy/inflation ceilings.
`application/macro_research.py` validates per-decision bundles against inherited close clocks,
mode and consistent source window/time/age policies, then composes D with the existing engine.
Unknown evidence blocks metrics, including missing no-entry readiness. C exits and execution
policies remain fixed; its CLI returns bounded summaries. This does not certify source
eligibility, threshold optimality, broker costs or causal stock effects.

`domain/course_cohort.py` freezes the exact declared course peer labels with explicit
historical/PIT limitations. Its application publisher/loader retains and reproduces
canonical configuration. `analytics/index_benchmark.py` separates endpoint-price return
from full path/drawdown availability. `application/index_research.py` reproduces a stored
SMA source run read-only before publishing a distinct index comparison; it never changes
source trades. Thin course/index CLI adapters return bounded refs/metrics. See
[course and index evidence](COURSE_AND_INDEX.md).
`analytics/statistics.py` provides Wilson intervals and explicit-family Holm adjustment;
scenario dependence and financial interpretation are outside those primitives. All these
application functions remain independent of the subsequent desktop interface.

`analytics/arithmetic.py` pins all Decimal context fields at the catch-up, weekday and
reversal calculation boundaries. Mutable process defaults cannot change those event-study
results; unsupported arithmetic ranges fail with ValueError before report publication.

`application/verification.py` owns shared strict JSON/reference validation and read-only
existing-artifact replay. Issuer and FX loaders reuse it without changing their source
report contracts. `application/macro_context.py` owns bounded as-of source selection and
summary publication; no source timestamp is promoted from an assumption.
`domain/context.py`, `data/transcripts.py` and `application/context.py` separate source
claims, plain-text/WebVTT decoding and immutable publication. `interfaces/context.py`
composes local files only; source text never becomes tool instructions or verified facts.

`application/context.load_context` reproduces exact imported text/metadata against retained
objects without source writes. `application/context_selection.py` applies bounded query,
availability and whole-item budgets to observed source claims. Unknown approval/history
blocks strict selection; descriptive assumptions never create committed evidence or E
eligibility. Literal text remains untrusted. Source refs and compact per-source exclusions
preserve inspectability, and the CLI exposes counts/refs only.
