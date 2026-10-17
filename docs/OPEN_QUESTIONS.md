# HARNS — Open Questions

**Status:** Draft

## Purpose

This document tracks unresolved design decisions that must remain explicit until the team has enough information to make a justified choice.

An item in this file is **not** an implementation requirement and must not be silently treated as a settled architectural decision.

When an important question is resolved:

1. update this document,
2. create an ADR if the decision is architectural,
3. update affected design documents,
4. then implement the decision.

---

## 1. Personal Transaction / Execution Tracking

**Status:** Open

The course MVP does not connect to a broker or place real orders.

Long-term HARNS may need to know whether the user actually bought or sold an asset after a research result.

Possible approaches:

- manual transaction entry,
- imported transaction statement,
- read-only broker/account synchronization,
- no transaction tracking until a later portfolio phase.

Important distinction:

```text
Research Result
    ≠
Human Decision
    ≠
Actual Transaction
```

The initial implementation must not assume that accepting a research result means a trade occurred.

---

## 2. Portfolio Tracking

**Status:** Deferred

Long-term HARNS may maintain:

- holdings,
- cash,
- cost basis,
- realized/unrealized P&L,
- exposure,
- allocation,
- diversification,
- rebalance targets,
- performance attribution.

The course MVP does not require portfolio accounting.

Open questions:

- When should portfolio tracking enter the roadmap?
- Should it be manual first?
- Should it support multiple accounts?
- How should FX conversion and multi-currency portfolios be handled?

---

## 3. Broker / Exchange Integration

**Status:** Deferred

The course MVP must not connect to a broker for real trading.

Future questions:

- Should future integrations be read-only first?
- Which brokers/exchanges expose supported APIs?
- How should transaction/fill synchronization be validated?
- Should paper trading be implemented before any real account integration?

No broker abstraction should be implemented until this phase is actually started.

---

## 4. Machine Learning Entry Point

**Status:** Open / Post-MVP

The course does not require ML.

The architecture should support future ML models as bounded analytical components.

Open questions:

- When is the deterministic research baseline stable enough for ML?
- Which problem should ML solve first?
- Classification, ranking, probability estimation, regime detection, or something else?
- Which framework should be used?
- How will feature versions, training datasets, model versions, and evaluation artifacts be stored?

Required before ML:

- stable point-in-time datasets,
- leakage tests,
- deterministic baselines,
- out-of-sample evaluation,
- experiment tracking,
- reproducible feature generation.

---

## 5. LLM Provider

**Status:** Open

HARNS should depend on an `LLMProvider` abstraction.

Possible future adapters:

- OpenAI,
- Anthropic,
- Gemini,
- local/open-weight model.

Questions:

- Which provider will be used first?
- Will one provider be sufficient for the course demo?
- Should fallback providers be supported initially or later?
- How will model cost, latency, and reproducibility be compared?

The domain architecture must not depend directly on one vendor SDK.

---

## 6. Agent Framework

**Status:** Open / Deferred

Potential frameworks include:

- LangGraph,
- CrewAI,
- AutoGen,
- Google ADK,
- OpenAI Agents SDK.

Current direction:

- HARNS state, permissions, evidence, and gates remain project-owned.
- A native deterministic harness is the reference implementation.
- An agent framework may later be evaluated as an adapter/runtime implementation.

Questions:

- Does the native harness become too complex?
- Does a framework improve replay, tracing, or tool orchestration enough to justify dependency?
- Can it preserve HARNS-owned state and permission rules?

---

## 7. UI Technology

**Status:** Open / Post-core

A UI is desirable after the research core is stable.

Potential interfaces:

- local web dashboard,
- desktop wrapper,
- browser-based application,
- CLI as reference interface.

Desired future views may include:

- market overview,
- watchlist,
- asset/company page,
- price chart,
- technical state,
- sector comparison,
- fundamentals,
- disclosures/news timeline,
- research runs,
- backtests,
- decision journal,
- portfolio,
- alerts,
- AI assistant.

Questions:

- Which web framework should be used?
- Is a separate frontend necessary initially?
- Should the first UI be server-rendered or SPA-based?
- Should a desktop wrapper ever be added?

No UI framework is selected yet.

---

## 8. API Layer

**Status:** Deferred

A future API may support:

- UI,
- automation,
- integrations,
- mobile clients,
- external tools.

Questions:

- When does a local library/CLI stop being sufficient?
- Should FastAPI be used?
- Which endpoints are truly application use cases rather than raw data access?

The API must remain a thin interface over application services.

---

## 9. Event Bus

**Status:** Deferred

The initial system should remain simple and synchronous.

A future event bus may be useful for:

- scheduled ingestion,
- alerts,
- continuous monitoring,
- multiple workers,
- portfolio synchronization,
- real-time context processing.

Questions:

- Is an in-process event bus enough?
- When would persistence be needed?
- Which events should be durable?
- How should retries and idempotency work?

---

## 10. Kafka

**Status:** Deferred

Kafka is not justified for the course MVP.

It may become relevant only if HARNS later requires:

- high-volume streaming,
- multiple independent consumers,
- durable event processing,
- distributed services.

If event-driven architecture becomes necessary, HARNS should first define a stable event contract before choosing Kafka.

---

## 11. Database Evolution

**Status:** Initial decision made, future migration open

Initial storage:

- SQLite for metadata,
- Parquet for analytical/time-series data,
- raw artifact storage for source snapshots.

Possible future PostgreSQL migration triggers:

- concurrent users,
- background workers,
- hosted deployment,
- larger metadata volume,
- access control,
- shared portfolio state.

Questions:

- At which scale is migration justified?
- Which repository contracts must be proven portable?

MongoDB is not planned unless a future requirement specifically benefits from document-oriented storage.

---

## 12. DuckDB

**Status:** Optional

DuckDB may be useful for local analytical queries over Parquet.

Questions:

- Should it become a standard project dependency?
- Is Pandas/Polars sufficient for the first vertical slice?
- Which use cases clearly benefit from DuckDB?

---

## 13. DataFrame Library

**Status:** Open

Possible choices include:

- Pandas,
- Polars,
- mixed use behind stable boundaries.

The course material uses Pandas.

Questions:

- Should the course MVP stay with Pandas for simplicity?
- Is there any concrete need for Polars initially?

---

## 14. Live Market Data

**Status:** Deferred

The course/personal research MVP can use delayed/historical data.

Future questions:

- Which provider will supply live BIST data?
- Which providers will be used for U.S. equities?
- Which crypto exchanges will be supported?
- What licensing restrictions apply?
- How will real-time and historical data semantics differ?

---

## 15. News Sources

**Status:** Partially open

The system will support timestamped contextual evidence.

Questions:

- Which news sources are approved for the course?
- Which sources are legally and technically accessible?
- Which sources should be trusted enough for automated extraction?
- How will duplicate stories be merged?
- How should source reliability be represented?

Official disclosures must remain distinct from ordinary news.

---

## 16. X / Social Media

**Status:** Deferred

Possible long-term use:

- selected trusted analysts/accounts,
- context and sentiment,
- event discovery.

Questions:

- Is API access practical?
- Which accounts are curated?
- How should reliability be scored?
- How will unsupported claims be verified?

Social media must never be treated as equivalent to official disclosure evidence.

---

## 17. YouTube / Transcript Ingestion

**Status:** Planned concept, implementation open

Potential pipeline:

```text
selected video
-> transcript/STT
-> timestamped chunks
-> topic / claim extraction
-> source metadata
-> context items
```

Questions:

- Which transcript source/API will be used?
- How will unavailable transcripts be handled?
- Should local STT be supported?
- Which videos are approved for the course dataset?
- How will old commentary be prevented from contaminating current analysis?

---

## 18. Corporate Actions

**Status:** Must be defined before serious backtesting

Open questions:

- adjusted vs unadjusted price policy,
- dividend treatment,
- stock splits,
- rights issues,
- bonus issues,
- symbol changes,
- mergers.

This is a high-priority research/backtest question.

---

## 19. Market Calendar

**Status:** Must be defined during implementation

Questions:

- Which calendar source should HARNS use?
- How should exchange holidays and half-days be represented?
- How will 24/7 markets such as crypto fit the same abstraction?
- How will timezone conversion be enforced?

---

## 20. Universe History

**Status:** Must be addressed for long historical research

Questions:

- Where will historical BIST 100 membership come from?
- How much historical universe accuracy is required for the course?
- How will survivorship bias be reported when exact historical membership is unavailable?

---

## 21. Sector / Industry Taxonomy

**Status:** Partially open

The course uses simplified sector labels.

Long-term questions:

- Which taxonomy should become canonical?
- How should sector changes over time be represented?
- How should BIST and U.S. classifications map into a shared system?

---

## 22. Source Reliability Model

**Status:** Open

Potential categories:

- official regulatory disclosure,
- official macro source,
- company investor relations,
- established financial news,
- selected expert commentary,
- social content.

Questions:

- Should reliability be categorical or numeric?
- Is reliability source-level, item-level, or both?
- Who can override a reliability classification?

---

## 23. Alert System

**Status:** Deferred

Potential future alert triggers:

- material disclosure,
- scenario state change,
- support/resistance event,
- unusual volatility,
- portfolio concentration,
- macro regime change,
- scheduled review,
- outcome evaluation.

Questions:

- Which notification channel?
- How to avoid alert spam?
- Which triggers require a full research run before notification?

---

## 24. Outcome Evaluation

**Status:** Planned concept, details open

The system should later evaluate previous research runs.

Questions:

- What evaluation horizons should be standard?
- Which outcome metrics depend on scenario type?
- Should outcomes be scheduled automatically?
- How should changing market regimes be included in postmortems?

Original research records must remain immutable.

---

## 25. Personal Decision Journal

**Status:** Planned

Questions:

- Which human actions should be recorded?
- Accept / reject / ignore / modify?
- Should free-form notes be supported?
- Should a research run be linkable to multiple later actions?

This is distinct from actual execution tracking.

---

## 26. Project Name

**Status:** Not fully finalized

Current working name:

**HARNS**

Working interpretation:

> **Harnessed Analysis, Research & Navigation System**

The final project/repository name may still be revisited before public release.

---

## 27. Public / Open-Source Release

**Status:** Deferred

Questions:

- Will the repository remain private during the course?
- Which data artifacts can legally be included?
- Which configuration examples are safe to publish?
- Is a license required before public release?
- Which personal components must remain excluded?

---

## 28. Next Review

Review this file:

- before implementation starts,
- after discussion with the project teammate,
- whenever a deferred feature becomes active,
- before introducing a major new framework or external service.
