# HARNS — Vision and Scope

**Status:** Draft

## 1. Purpose

HARNS is a modular, evidence-driven financial research and decision-support system.

Its first implementation is being developed for the CSE-481 Engineering Economics course using BIST 100 data. However, the core architecture is intentionally designed so that the system can later support additional asset classes such as U.S. equities, cryptocurrencies, foreign exchange, gold, commodities, and ETFs without redesigning the research engine.

HARNS is intended to become a long-lived personal financial research system rather than a one-semester disposable prototype.

## 2. Core Vision

The long-term vision is to build a personal financial research agent that can:

- collect financial and market data from multiple sources,
- analyze assets using deterministic analytical tools,
- test hypotheses against historical data,
- incorporate fundamental, technical, macroeconomic, news, and expert-commentary context,
- explain its conclusions using traceable evidence,
- remember previous analyses and human decisions,
- evaluate how past conclusions performed,
- support natural-language interaction,
- and gradually evolve into a multi-asset personal research environment.

The system should help answer questions such as:

> "What is happening with ASELS right now?"

> "Why did the system consider this stock interesting?"

> "Has this type of reversal historically worked?"

> "How does this company compare with its sector?"

> "What changed since the previous analysis?"

> "What evidence supported this conclusion?"

> "How did similar decisions perform in the past?"

The system must prefer an honest **inconclusive** result over an unsupported confident answer.

## 3. Core Principle

HARNS follows the principle:

> **Deterministic tools calculate.**  
> **Agents interpret.**  
> **The harness controls.**  
> **Historical tests challenge hypotheses.**  
> **Evidence supports claims.**  
> **The human makes the final decision.**

The LLM must not invent financial facts or silently perform calculations that should be produced by deterministic tools.

## 4. Course Project Scope

The first HARNS milestone must satisfy the requirements of the CSE-481 Engineering Economics project.

The course version focuses on a selected BIST 100 research universe and includes:

- reproducible market-data pipelines,
- technical analysis,
- sector-relative analysis,
- fundamental analysis,
- macroeconomic context,
- news and speech context,
- historical testing and backtesting,
- evidence generation,
- data-quality and risk gates,
- a stateful agent harness,
- MCP-exposed analytical tools,
- memory and replay,
- human review,
- and explainable research outputs.

The four mandatory research scenarios are:

1. Sector Relative-Value / Catch-Up
2. Weekday and Multi-Day Pattern
3. Technical Reversal Events
4. Quarterly Fundamental Change and Price Reaction

The course system is an educational and research system.

It must not:

- connect to a broker for real trading,
- automatically place real orders,
- manage real money,
- or present its output as guaranteed investment advice.

## 5. Long-Term Personal Scope

After the course milestone, HARNS may gradually evolve into a personal multi-asset financial research platform.

Potential future asset classes include:

- BIST equities,
- U.S. equities,
- cryptocurrencies,
- FX,
- gold and other commodities,
- ETFs and funds.

The architecture must therefore avoid hard-coding BIST-specific assumptions into the domain core.

Market-specific behavior should be implemented through providers, market profiles, capabilities, and adapters.

Example:

- a BIST equity may support company fundamentals and KAP disclosures,
- a U.S. equity may use different fundamental and regulatory data sources,
- a cryptocurrency may support exchange, funding, and 24/7 market data but have no company balance sheet.

The shared research core should continue to operate wherever the required capability is available.

## 6. Primary User

The initial primary user is the project developer.

HARNS is therefore optimized first for:

- correctness,
- transparency,
- personal research usefulness,
- reproducibility,
- extensibility,
- and long-term maintainability.

Multi-user SaaS concerns are not an initial priority.

The architecture should nevertheless avoid design choices that unnecessarily prevent future API or UI development.

## 7. What Makes HARNS Different

HARNS should not become only another price-chart dashboard.

Its main value should come from combining:

- multiple financial data layers,
- reproducible research scenarios,
- historical verification,
- evidence-backed AI reasoning,
- data-quality checks,
- decision history,
- outcome evaluation,
- and replayable analysis.

A chart answers:

> "What happened to the price?"

HARNS should additionally help answer:

> "What conditions existed?"

> "What evidence mattered?"

> "Has this happened before?"

> "Was the historical pattern stable?"

> "What contradicts the hypothesis?"

> "What did the system conclude at that time?"

> "What did the human decide?"

> "What happened afterward?"

## 8. Research Before Recommendation

HARNS must treat financial ideas as hypotheses rather than truths.

For example:

> "Stocks lagging a strong sector may later catch up."

HARNS should not assume this statement is true.

It should:

1. define the hypothesis,
2. collect the relevant data,
3. calculate deterministic metrics,
4. identify comparable historical events,
5. perform historical evaluation,
6. measure uncertainty and risk,
7. construct supporting and contradicting evidence,
8. allow an agent to explain the findings,
9. and expose the result for human review.

A failed hypothesis is still a valid research result.

## 9. Evidence-Driven Reasoning

The system may observe a large number of features, but the final explanation should rely on a smaller explicit evidence set.

Example:

```text
Observed Context
├── RSI
├── MACD
├── SMA
├── sector returns
├── revenue growth
├── leverage
├── FX
├── interest rates
├── KAP events
├── news
└── historical events

Committed Evidence
├── E1: stock is 7.8% behind its sector median
├── E2: KAMA slope has turned positive
├── E3: revenue growth improved
├── E4: 14 of 22 comparable events produced a positive 5-day return
└── E5: the result became unstable during sideways regimes
```

The purpose is to prevent the AI from turning dozens of unrelated features into an unsupported narrative.

Supporting evidence and contradicting evidence must both be preserved.

## 10. Memory and Historical Accountability

HARNS should eventually maintain three distinct forms of memory.

### Temporal Memory

What changed over time?

Examples:

- prices,
- volume,
- indicators,
- fundamentals,
- interest rates,
- FX,
- inflation.

### Episodic Memory

What happened during previous research runs?

Examples:

- research question,
- evidence,
- system conclusion,
- backtest result,
- human review,
- later outcome.

### Procedural Memory

How should the system operate?

Examples:

- workflow order,
- tool permissions,
- quality rules,
- research templates,
- risk gates.

Historical records should be replayable rather than silently overwritten.

## 11. Human Decision Boundary

A system conclusion is not automatically a human decision.

A human decision is not automatically a real transaction.

These concepts must remain separate.

Example:

```text
Research Result
    ↓
Human Review
    ↓
Possible Real-World Action
```

The exact future design for personal transaction tracking and broker/account synchronization remains unresolved and must not be assumed by the initial architecture.

This topic is tracked separately in `OPEN_QUESTIONS.md`.

## 12. AI and Machine Learning

AI agents are part of the architecture, but they do not replace deterministic financial tools.

Agents may:

- interpret a research question,
- select approved research workflows,
- compare evidence,
- identify contradictions,
- explain results,
- summarize uncertainty,
- and produce structured research reports.

Agents must not:

- invent market data,
- invent financial ratios,
- bypass quality gates,
- modify historical data,
- silently use future information,
- or declare unsupported statistical conclusions.

Machine learning is not required for the initial implementation.

However, the architecture should allow future ML models to be added as independent signal or research components without replacing the existing scenario, evidence, backtest, and risk layers.

## 13. Interface Vision

HARNS should be usable through multiple interfaces over time.

Possible interfaces include:

- CLI,
- local web dashboard,
- AI chat interface,
- MCP-compatible AI clients,
- API,
- scheduled notifications.

These interfaces must remain thin layers over the same application and research core.

The financial logic must not live inside the UI.

A future asset page may include:

- price charts,
- technical state,
- sector comparison,
- fundamentals,
- macro context,
- disclosures and news,
- historical scenario results,
- past research runs,
- past decisions,
- and AI explanations with evidence.

## 14. Non-Goals for the Initial Version

The initial course implementation will not attempt to build:

- an autonomous trading robot,
- real broker execution,
- real-money portfolio management,
- high-frequency trading infrastructure,
- a multi-user SaaS platform,
- microservices,
- Kafka-based distributed infrastructure,
- complex deep-learning prediction models,
- a generic web crawler,
- unrestricted autonomous agents,
- or a full production brokerage application.

These features may only be introduced later when a concrete requirement justifies their complexity.

## 15. Engineering Quality Goals

HARNS should be developed as a serious long-term software system.

Important engineering goals include:

- modular design,
- low coupling,
- high cohesion,
- explicit interfaces,
- SOLID principles where appropriate,
- DRY without premature abstraction,
- reproducible research,
- deterministic calculations,
- typed domain contracts,
- clear dependency direction,
- point-in-time correctness,
- data provenance,
- schema and dataset versioning,
- secure secret handling,
- auditability,
- replayability,
- testing,
- and documented architectural decisions.

The objective is not to maximize the number of frameworks or technologies.

The objective is to keep the core understandable, replaceable, testable, and extensible.

## 16. Success Definition

The first major success milestone is not:

> "HARNS predicted tomorrow's stock price."

A successful course version means:

- the required BIST scenarios work end-to-end,
- data can be reproduced and traced,
- historical information is correctly time-aligned,
- calculations are deterministic,
- backtests include realistic constraints,
- evidence supports the generated conclusions,
- the harness prevents invalid workflows,
- human review is recorded,
- previous research can be replayed,
- and the architecture can later accept new markets without a core rewrite.

The long-term success criterion is that HARNS becomes a financial research system that remains useful and understandable years after its initial university project.
