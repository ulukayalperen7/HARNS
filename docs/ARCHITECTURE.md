# HARNS — Architecture

**Status:** Reconciled planning baseline; ready for ADR review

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
- one deployable application boundary,
- clear internal modules,
- explicit interfaces between modules,
- low coupling,
- high cohesion,
- no microservices in the initial system.

The goal is to keep the system simple enough to develop and debug locally while preserving strong boundaries so that parts can later be replaced, scaled, or exposed independently.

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

Raw/source captures precede normalization; SQLite stores metadata and manifests, while immutable analytical artifacts use Parquet.

---

## 5. Recommended Module Boundaries

These are ownership boundaries, not instructions to create every package.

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
| context | Disclosure/news/transcript processing and extraction with provenance | Treating source instructions as harness instructions |
| storage/infrastructure | Repository/artifact persistence and LLM/provider SDK implementations | Owning domain policy |
| interfaces | Thin CLI/UI/MCP/API adapters over approved use cases | Duplicated financial logic or bypassing gates |

Domain evidence entities belong to core/domain; evidence assembly and verification services are invoked by the harness. Context extraction may request an approved LLM operation through the harness; deterministic scenarios never invoke models.

Ports belong to the stable consuming layer: dataset access to the research/application consumer, run/artifact persistence to application, and model invocation to harness. Concrete adapters are connected at the application composition boundary. Avoid a generic plugin framework or creating unused interfaces.

---

## 6. Dependency Direction

```text
interfaces -> application/harness
application/harness -> research/scenarios, strategies, historical evaluation, evidence
research/scenarios and historical evaluation -> analytics
all stable consumers -> core/domain
infrastructure/adapters -> the ports they implement
```

Source-code dependency follows contracts inward; runtime orchestration can invoke an adapter through a port without importing its implementation into the core.

The application acquires/captures/normalizes/publishes data through the data boundary, then passes pinned snapshot inputs to research. Scenarios and analytics must not fetch through providers, tools, or each other. Historical evaluation separates decision-visible inputs from outcome data.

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

It produces versioned event/trade tables, metrics, warnings and evidence. It must not fetch current fundamentals, read a user's current portfolio, place orders, silently retune parameters or overwrite prior results.

---

## 13. Harness Boundary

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

Financial formulas belong in deterministic analytics.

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

Specialized agent roles may exist as logical roles, but the system should not initially require a complex autonomous multi-agent framework.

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

HARNS will initially use:

- **raw files** for immutable original artifacts or accurately labeled source captures,
- **Parquet** for large analytical and time-series datasets,
- **SQLite** for metadata, runs, decisions, evidence metadata, versions, and audit information.

A query engine such as DuckDB may later be used to query Parquet efficiently, but it should not become a required domain dependency.

Storage access should go through repository/artifact interfaces rather than leaking database-specific models into the application core.

---

## 17. Memory Model

[AI_AND_HARNESS](AI_AND_HARNESS.md#17-memory) owns temporal, episodic and procedural memory and their historical visibility. These map to versioned data, run records and policies; no separate memory platform is required.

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

## 19. Future ML Extension

Machine learning is optional and should be integrated as another bounded analytical component.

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

The initial implementation stays local and synchronous. Background jobs or event processing may be considered for concrete scheduled ingestion, alerts or concurrency requirements. Do not choose a message broker or implement event infrastructure before those requirements exist. See [post-MVP questions](OPEN_QUESTIONS.md#post-mvp).

---

## 21. Interfaces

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

The UI should consume application use cases and read models rather than directly querying provider internals.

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
- provider credentials must be isolated,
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
- multi-user deployment,
- PostgreSQL migration,
- autonomous monitoring.

These must not be accidentally introduced as hidden assumptions.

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
- external frameworks can be replaced without rewriting the core,
- and future features can be introduced without breaking the course research engine.
