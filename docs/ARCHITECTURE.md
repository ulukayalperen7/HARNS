# HARNS — Architecture

**Status:** Draft

## 1. Purpose

This document defines the high-level software architecture of HARNS.

HARNS is designed as a long-lived, modular financial research and decision-support system. The first implementation targets the CSE-481 BIST 100 course project, while the core architecture must remain extensible to future asset classes such as U.S. equities, cryptocurrencies, FX, gold, commodities, ETFs, and funds.

This document defines module boundaries, dependency direction, communication rules, extension points, and the separation between deterministic analysis, AI reasoning, historical testing, evidence, and human review.

---

## 2. Architectural Style

HARNS will initially use a **modular monolith**.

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
                           USER
                            |
                +-----------+-----------+
                |                       |
               UI                      CLI
                |                       |
                +-----------+-----------+
                            |
                            v
                   APPLICATION LAYER
                            |
                            v
                    RESEARCH HARNESS
        state + permissions + workflow + gates
                            |
          +-----------------+-----------------+
          |                 |                 |
          v                 v                 v
      SCENARIOS           AGENTS            TOOLS
  research questions   interpretation    calculations
          |                 |                 |
          +-----------------+-----------------+
                            |
                            v
                     BACKTEST ENGINE
                            |
                            v
                    EVIDENCE BUNDLE
                            |
                            v
                 QUALITY / RISK GATES
                            |
                            v
                    AI EXPLANATION
                            |
                            v
                     HUMAN REVIEW
                            |
                            v
                 DECISION / REPLAY LOG
```

The data side is separate:

```text
Yahoo / Fintables / KAP / TCMB / TÜİK / Fed / News / YouTube
Future: US providers / crypto exchanges / FX / commodity providers
                              |
                              v
                           PROVIDERS
                              |
                              v
                         NORMALIZATION
                              |
                              v
                       CANONICAL MODELS
                              |
              +---------------+---------------+
              |               |               |
             RAW            PARQUET         SQLITE
```

---

## 5. Recommended Module Boundaries

The exact package names may evolve, but the conceptual boundaries are:

```text
src/
├── core/
│   ├── instruments/
│   ├── universe/
│   ├── time/
│   ├── evidence/
│   └── common_models/
│
├── data/
│   ├── providers/
│   ├── normalization/
│   ├── registry/
│   └── datasets/
│
├── analytics/
│   ├── technical/
│   ├── fundamental/
│   ├── sector/
│   ├── macro/
│   └── statistics/
│
├── research/
│   ├── scenarios/
│   └── registry/
│
├── backtest/
│
├── context/
│   ├── disclosures/
│   ├── news/
│   └── transcripts/
│
├── tools/
│
├── harness/
│   ├── states/
│   ├── gates/
│   ├── evidence/
│   ├── memory/
│   ├── llm/
│   └── replay/
│
├── storage/
│
└── interfaces/
    ├── cli/
    ├── mcp/
    └── ui/        # later
```

This is a target structure, not a requirement to create every package immediately.

Only modules required by the current implementation should be created.

---

## 6. Dependency Direction

Dependencies should flow inward toward stable domain contracts.

Preferred direction:

```text
interfaces
    |
    v
application / harness
    |
    +--> research
    +--> backtest
    +--> tools
    +--> agents
    |
    v
analytics
    |
    v
core
```

Infrastructure adapters implement interfaces defined by stable layers.

Examples:

```text
YahooPriceProvider ------> PriceProvider contract
SQLiteRunRepository -----> RunRepository contract
OpenAIAdapter -----------> LLMProvider contract
MCP adapter -------------> application tools
```

The core must not import infrastructure implementations.

---

## 7. Domain Independence

The core must not be modeled as "BIST-only".

The main financial identity should be an abstract instrument.

Example:

```text
Instrument
  internal_id
  symbol
  venue
  market
  asset_class
  quote_currency
  timezone
  instrument_type
```

Example instances:

```text
THYAO
  asset_class = EQUITY
  venue = BIST
  quote_currency = TRY
```

```text
NVDA
  asset_class = EQUITY
  venue = NASDAQ
  quote_currency = USD
```

```text
BTCUSDT
  asset_class = CRYPTO
  venue = BINANCE
  quote_currency = USDT
```

A provider-specific symbol such as `THYAO.IS` must not become the canonical identity of the instrument.

---

## 8. Capabilities

Different instruments and markets support different analytical capabilities.

Example:

```text
BIST equity
  ✓ OHLCV
  ✓ corporate fundamentals
  ✓ disclosures
  ✓ dividends
  ✓ sector comparison

US equity
  ✓ OHLCV
  ✓ corporate fundamentals
  ✓ regulatory filings
  ✓ dividends
  ✓ sector comparison

Crypto asset
  ✓ OHLCV
  ✓ exchange data
  ✓ 24/7 trading
  ? funding / derivatives data
  ✗ company balance sheet
  ✗ KAP-style disclosures
```

Research scenarios must declare required capabilities.

If an instrument does not support a required capability, the system should return a structured unsupported/incomplete result instead of failing unpredictably.

---

## 9. Provider Architecture

Providers are adapters responsible for external acquisition and normalization.

Examples:

- `PriceProvider`
- `FundamentalsProvider`
- `MacroProvider`
- `DisclosureProvider`
- `NewsProvider`
- `TranscriptProvider`
- `CorporateActionProvider`
- `UniverseProvider`
- `ClassificationProvider`

A provider should return canonical data plus metadata, not only a raw DataFrame.

Conceptual result:

```text
DataResult
  data
  provider_id
  provider_version
  retrieved_at
  coverage
  schema_version
  source_references
  raw_artifact_ids
  warnings
```

This makes provider replacement possible without rewriting analytics.

---

## 10. Research Scenarios

A scenario represents a structured research question.

Examples required by the course:

1. Sector Relative-Value / Catch-Up
2. Weekday and Multi-Day Pattern
3. Technical Reversal Event
4. Quarterly Fundamental Change and Price Reaction

A scenario should:

- declare required inputs,
- validate preconditions,
- call deterministic analytics,
- produce metrics,
- identify historical events when relevant,
- produce candidate evidence,
- return warnings,
- never directly call an LLM.

Conceptually:

```text
Scenario
  input
  requirements
  validate()
  execute()
  metrics
  evidence_candidates
  warnings
```

---

## 11. Strategy Layer

A strategy is not a hard-coded stock-specific script.

Strategies should be reusable across compatible instruments and should follow a shared structure.

The Week 3 course framework suggests the following conceptual contract:

```text
StrategyDefinition
  input_data
  signal_detection
  filters
  entry_rule
  initial_stop_rule
  trade_management_rule
  exit_rule
  evaluation_method
```

A strategy should be parameterized by configuration, not duplicated per stock.

Example:

```text
run_strategy(
    instrument_id = "ASELS",
    strategy_id = "volume_breakout_v1",
    parameters = {...}
)
```

The same strategy can then be evaluated on another compatible instrument.

---

## 12. Backtesting Boundary

Backtesting is a separate historical simulation concern.

It answers:

> What would this rule have done under stated assumptions using information that was available at that time?

Backtesting must not:

- use future information,
- read current user portfolio state,
- place real orders,
- silently change strategy parameters,
- overwrite historical evidence.

It should consume:

- historical canonical datasets,
- strategy definitions,
- transaction-cost assumptions,
- market rules,
- benchmark definitions.

It should produce a versioned result artifact.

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

- **raw files** for original downloaded source artifacts,
- **Parquet** for large analytical and time-series datasets,
- **SQLite** for metadata, runs, decisions, evidence metadata, versions, and audit information.

A query engine such as DuckDB may later be used to query Parquet efficiently, but it should not become a required domain dependency.

Storage access should go through repository/artifact interfaces rather than leaking database-specific models into the application core.

---

## 17. Memory Model

HARNS should distinguish:

### Temporal Memory

Historical state and time series.

Examples:

- price,
- volume,
- indicators,
- fundamentals,
- FX,
- inflation.

### Episodic Memory

Past research cases.

Examples:

- question,
- evidence,
- result,
- backtest,
- human review,
- later outcome.

### Procedural Memory

Workflow knowledge.

Examples:

- allowed steps,
- tool policies,
- gate policies,
- research templates.

These concerns may use different storage mechanisms even if they are all exposed through a unified application experience.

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

The exact future design for personal execution tracking, broker synchronization, and portfolio state is unresolved and belongs in `OPEN_QUESTIONS.md`.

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

## 20. Future Event-Driven Extension

The initial implementation should remain synchronous and local where possible.

If future requirements justify:

- continuous market monitoring,
- background ingestion,
- alerts,
- multiple workers,
- real-time data,
- portfolio synchronization,

an internal event abstraction may be introduced.

A future Kafka implementation should be possible behind that abstraction, but Kafka is not part of the initial course architecture.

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
- Kafka,
- specific ML framework,
- live market-data provider,
- multi-user deployment,
- PostgreSQL migration,
- autonomous monitoring.

These must not be accidentally introduced as hidden assumptions.

See `OPEN_QUESTIONS.md`.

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
