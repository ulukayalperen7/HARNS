# HARNS — Roadmap

**Status:** Draft

## 1. Purpose

This roadmap defines the order in which HARNS should evolve.

The immediate objective is to satisfy the CSE-481 course project with a strong research core.

The long-term objective is to grow the same core into a personal multi-asset financial research and decision-support system without requiring a rewrite.

The roadmap intentionally separates:

- what must be designed now,
- what must be implemented for the course,
- what should be enabled for later,
- and what should not be built yet.

---

## 2. Guiding Rule

> **Build the smallest complete vertical slice first, then expand.**

Do not implement every future idea before the core research workflow works end-to-end.

---

## 3. Phase 0 — Planning and Architecture

**Goal:** freeze the first justified architecture before application code.

Deliverables:

- `VISION_SCOPE.md`
- `ARCHITECTURE.md`
- `DOMAIN_MODEL.md`
- `DATA_AND_PROVENANCE.md`
- `RESEARCH_AND_BACKTESTING.md`
- `AI_AND_HARNESS.md`
- `DEVELOPMENT.md`
- `OPEN_QUESTIONS.md`
- ADR process
- first implementation roadmap

Key decisions:

- modular monolith,
- provider-independent core,
- canonical instrument identity,
- versioned universe,
- SQLite + Parquet + raw artifacts,
- scenarios as first-class research concepts,
- deterministic tools,
- controlled harness,
- evidence and replay,
- MCP as adapter,
- no broker/live trading in course MVP.

Exit condition:

> Both contributors understand the target system and unresolved questions are explicitly documented.

---

## 4. Phase 1 — Repository and Python Foundation

**Goal:** create a clean implementation base.

Tasks:

- choose Python version,
- choose dependency-management approach,
- create `src/` structure,
- configure formatting/lint/type/test tools,
- configure test structure,
- define base configuration system,
- create initial logging,
- create core error types,
- create CI after local workflow is stable.

Do not yet implement every module.

Exit condition:

> A minimal typed/tested Python package can run locally and in CI.

---

## 5. Phase 2 — Core Domain and Storage Contracts

**Goal:** implement the minimum stable domain needed by every future feature.

Implement:

- `InstrumentId`
- `Instrument`
- provider symbol mapping,
- `Universe`,
- basic classification/sector mapping,
- time semantics,
- dataset manifest,
- raw artifact reference,
- repository interfaces,
- artifact-store interface.

Storage:

- SQLite metadata,
- Parquet analytical artifacts,
- raw source directory.

Exit condition:

> HARNS can identify an instrument/universe and persist/reload versioned dataset metadata without analysis logic.

---

## 6. Phase 3 — Market Data Vertical Slice

**Goal:** first real end-to-end data pipeline.

Scope:

- 5–10 BIST equities initially,
- XU100 benchmark,
- Yahoo/yfinance price provider,
- normalization,
- OHLCV validation,
- Parquet storage,
- dataset manifest,
- replayable load.

Pipeline:

```text
Yahoo
-> provider
-> raw response
-> normalize
-> quality check
-> versioned Parquet
-> manifest
```

Exit condition:

> The same stored dataset can be loaded repeatedly and produces the same canonical bars.

---

## 7. Phase 4 — Deterministic Analytics Foundation

**Goal:** reusable calculations independent from provider code.

Implement course-relevant analytics:

- returns,
- SMA,
- EMA,
- RSI,
- MACD,
- Bollinger,
- ATR,
- KAMA,
- Supertrend,
- Ichimoku,
- support/resistance,
- volume features,
- sector-relative metrics.

Add unit tests and deterministic fixtures.

Exit condition:

> Analytics accepts canonical data and does not know where the data came from.

---

## 8. Phase 5 — First End-to-End Research Scenario

**Goal:** prove the architecture with one complete scenario.

Recommended first vertical scenario:

**Sector Relative-Value / Catch-Up**

Why:

- uses price data,
- requires universe and sector concepts,
- demonstrates multi-stock comparison,
- produces historical events,
- naturally creates evidence,
- tests generic design.

Pipeline:

```text
question
-> dataset snapshot
-> sector peers
-> lag metric
-> historical events
-> forward relative returns
-> evidence
-> report
```

No LLM required yet.

Exit condition:

> One scenario runs reproducibly from stored data to evidence output.

---

## 9. Phase 6 — Backtesting / Event Evaluation Engine

**Goal:** establish historical verification before AI.

Implement:

- benchmark alignment,
- transaction-cost model,
- event-study support,
- position-based backtest support where needed,
- max drawdown,
- cumulative return,
- trade/event count,
- hit rate,
- OOS split,
- warnings for insufficient sample.

Add hard tests for look-ahead leakage.

Exit condition:

> Historical rules can be evaluated using explicit assumptions and versioned results.

---

## 10. Phase 7 — Remaining Course Scenarios

Implement:

### Weekday and Multi-Day Pattern

- occurrence counts,
- mean/median,
- cost-adjusted result,
- OOS stability.

### Technical Reversal Event

- Bollinger,
- RSI extrema,
- KAMA,
- Supertrend,
- Ichimoku,
- support/resistance,
- forward-return event analysis.

### Quarterly Fundamental Change and Price Reaction

Requires fundamentals + publication-time semantics.

Exit condition:

> All four mandatory scenarios run through shared contracts.

---

## 11. Phase 8 — Fundamentals

**Goal:** add point-in-time company data.

Implement:

- Fintables adapter or approved alternative,
- canonical fundamental facts,
- publication/known timestamps,
- financial period handling,
- revenue/EBITDA/net-profit growth,
- profitability,
- leverage,
- liquidity,
- valuation metrics,
- simple score/ranking where justified.

Exit condition:

> Historical research cannot see fundamentals before they were public.

---

## 12. Phase 9 — Macro Context

Implement selected:

- USD/TRY,
- EUR/TRY,
- TCMB rate,
- TÜİK inflation,
- Fed rate.

Preserve:

- source,
- publication time,
- revisions where relevant.

Exit condition:

> Macro context can be joined to research runs without future-data leakage.

---

## 13. Phase 10 — Disclosures, News, and Speech Context

Priority order:

1. KAP / official disclosures,
2. company IR where useful,
3. selected financial news,
4. selected YouTube/public commentary.

Pipeline:

```text
source
-> raw artifact
-> timestamp
-> deduplication
-> entity/instrument mapping
-> extraction
-> ContextItem
```

Exit condition:

> Context is timestamped, traceable, and clearly distinguished from deterministic facts.

---

## 14. Phase 11 — Evidence and Quality/Risk Gates

Implement:

- observed context,
- committed evidence,
- supporting evidence,
- contradicting evidence,
- evidence IDs,
- deterministic numeric verifier,
- data-quality gates,
- sample-size gates,
- leakage gates,
- capability gates,
- research warnings.

Exit condition:

> A weak/invalid run can safely return `INCONCLUSIVE` or `BLOCKED_BY_DATA_QUALITY`.

---

## 15. Phase 12 — Stateful Harness

Implement explicit workflow states.

Reference:

```text
CREATED
-> QUESTION_VALIDATED
-> PLAN_APPROVED
-> DATA_ACQUIRED
-> DATA_QUALITY_CHECKED
-> ANALYSIS_EXECUTED
-> BACKTEST_EXECUTED
-> EVIDENCE_ASSEMBLED
-> RISK_REVIEWED
-> AI_EXPLANATION_GENERATED
-> HUMAN_REVIEW_PENDING
-> ACCEPTED / REJECTED / INCONCLUSIVE
-> CLOSED
```

Implement:

- allowed transitions,
- required artifacts,
- run events,
- retries where safe,
- failed-gate behavior,
- replay metadata.

Exit condition:

> A run cannot skip required controls.

---

## 16. Phase 13 — AI Explanation Layer

Add:

- `LLMProvider` abstraction,
- first model adapter,
- structured outputs,
- evidence-grounded explanation,
- contradiction handling,
- uncertainty reporting,
- model/prompt versioning.

Start with one controlled orchestrator/reasoning path.

Do not begin with autonomous multi-agent swarms.

Exit condition:

> AI can explain approved evidence without calculating or inventing the underlying facts.

---

## 17. Phase 14 — Human Review and Replay

Implement:

- accept/reject/modify/ignore or final selected review actions,
- human notes,
- immutable completed runs,
- run replay,
- comparison between historical runs.

Exit condition:

> The system can answer "Why did HARNS conclude this at that time?"

---

## 18. Phase 15 — MCP

Expose a small approved tool/resource surface.

Potential tools:

- resolve instrument,
- get price history,
- calculate indicators,
- run scenario,
- run backtest,
- get evidence,
- get research run,
- compare runs.

MCP must go through application/harness rules.

Exit condition:

> A compatible AI client can use HARNS tools without bypassing controls.

---

## 19. Phase 16 — Course UI / Demo Interface

Only after the core works.

Possible first interface:

- CLI + minimal local web UI.

Potential pages:

- market overview,
- asset/company page,
- research-run page,
- backtest page,
- evidence page,
- human-review page.

Exit condition:

> Course demo can show the complete workflow clearly without exposing internal complexity.

---

## 20. Phase 17 — Course Completion

Required final outputs include:

- source code / notebooks,
- environment instructions,
- fixed study universe,
- data dictionary,
- four scenario reports,
- macro/context integration,
- MCP definitions,
- stateful harness,
- decision/replay demo,
- backtests and benchmarks,
- harness experiment comparison,
- final technical report,
- classroom demo.

---

# Post-Course Roadmap

## 21. Phase 18 — Broader BIST Research

Add:

- larger BIST coverage,
- stronger universe history,
- richer sector taxonomy,
- more KAP history,
- more robust news context,
- scheduled ingestion,
- stronger evidence verification.

---

## 22. Phase 19 — Outcome Evaluation and Learning Journal

Implement:

- evaluation horizons,
- postmortems,
- run outcome linkage,
- strategy-version comparison,
- failure taxonomy.

The system may suggest improvements, but changes must be versioned and re-tested.

---

## 23. Phase 20 — Personal Watchlists and Alerts

Add:

- personal watchlists,
- scheduled research,
- event-triggered research,
- alert throttling,
- notification channels.

An alert should normally summarize a validated research run rather than emit an unsupported BUY/SELL message.

---

## 24. Phase 21 — U.S. Equities

Add:

- U.S. instrument/provider mappings,
- market calendar,
- USD handling,
- fundamentals/regulatory source,
- sector taxonomy,
- benchmark policy.

Target examples:

- NVDA,
- AAPL,
- MSFT.

The research core should remain unchanged wherever capabilities match.

---

## 25. Phase 22 — Crypto

Add:

- exchange provider,
- 24/7 market profile,
- crypto-specific instruments,
- optional funding/derivatives data,
- crypto-specific risk rules,
- crypto benchmark policy.

Do not force company-fundamental scenarios onto crypto.

---

## 26. Phase 23 — FX / Gold / Commodities

Add:

- FX instruments,
- commodity instruments,
- provider mappings,
- market-specific calendars,
- appropriate research scenarios,
- multi-currency comparison.

---

## 27. Phase 24 — Local Research Dashboard

Expand UI into a personal research workspace.

Potential features:

- charts,
- historical evidence overlay,
- company/asset pages,
- comparison views,
- scenario explorer,
- decision journal,
- historical replay,
- AI chat.

---

## 28. Phase 25 — Portfolio Tracking

Only after research core is mature.

Potential features:

- holdings,
- cost basis,
- cash,
- allocation,
- diversification,
- sector exposure,
- currency exposure,
- performance attribution,
- rebalance analysis.

Keep portfolio state separate from research/backtest state.

---

## 29. Phase 26 — Transaction Synchronization

Decision still open.

Possible progression:

1. manual entry,
2. statement import,
3. read-only broker/exchange sync,
4. paper trading,
5. real execution only if ever deliberately approved.

No automatic real-money execution is planned in the current architecture.

---

## 30. Phase 27 — Machine Learning

Possible uses:

- event ranking,
- regime classification,
- anomaly detection,
- probabilistic signals,
- feature interaction discovery.

Requirements before adoption:

- clean point-in-time datasets,
- baseline strategies,
- experiment tracking,
- OOS evaluation,
- leakage tests,
- model registry/versioning.

---

## 31. Phase 28 — Agent Framework Evaluation

Evaluate whether the native harness should optionally integrate:

- LangGraph,
- OpenAI Agents SDK,
- Google ADK,
- AutoGen,
- or another runtime.

Decision criterion:

> Does the framework improve capability while preserving HARNS-owned state, evidence, gates, and reproducibility?

---

## 32. Phase 29 — Event-Driven / Background Processing

Only if needed for:

- continuous monitoring,
- scheduled refresh,
- large ingestion,
- alerts,
- multiple workers.

Possible progression:

```text
synchronous
-> background jobs
-> in-process events
-> durable queue
-> Kafka only if justified
```

---

## 33. Phase 30 — PostgreSQL / Hosted Deployment

Consider only when local SQLite metadata is no longer appropriate.

Potential triggers:

- multiple users,
- concurrent workers,
- hosted service,
- stronger access controls,
- large persistent workload.

---

## 34. Explicitly Not Planned for Early Phases

Do not prioritize:

- Kubernetes,
- microservices,
- generic plugin marketplace,
- autonomous agent swarm,
- high-frequency trading,
- real broker execution,
- large deep-learning models,
- generic crawler,
- vector database without a real need.

---

## 35. Immediate Next Milestone

After planning documents are reviewed:

```text
M1:
Repository + Python foundation
        ↓
Canonical instrument/universe
        ↓
Yahoo BIST market-data pipeline
        ↓
Stored reproducible dataset
        ↓
First scenario end-to-end
```

The first implementation milestone should prove the architecture rather than maximize features.

---

## 36. Roadmap Review Rule

This roadmap is directional.

It should be updated when:

- the course requirements change,
- a major open question is resolved,
- a technical constraint is discovered,
- real usage proves a different priority,
- or a future feature becomes concrete.

Do not treat speculative later phases as current implementation requirements.
