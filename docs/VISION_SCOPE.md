# HARNS — Vision and Scope

**Status:** Reconciled planning baseline; ready for ADR review

Owns project goals, course/personal scope and non-goals. Implementation order belongs to [ROADMAP](ROADMAP.md), and terminology to [DOMAIN_MODEL](DOMAIN_MODEL.md#canonical-terminology).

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

The **full course MVP** must satisfy the CSE-481 Engineering Economics project. The **first vertical slice** proves one reproducible scenario and is not course completion; see [milestones](ROADMAP.md#first-vertical-slice).

The course version uses the instructor's frozen 30-stock study cohort and simplified sector map under the [universe policy](DATA_AND_PROVENANCE.md#8-universe), with explicit membership/coverage limitations. It includes:

- reproducible market-data pipelines,
- technical analysis,
- sector-relative analysis,
- fundamental analysis,
- macroeconomic context,
- news and speech context,
- historical event studies and reusable rule-based strategy backtests,
- strategy variants A–E and harness experiments A–E,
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
- or present personalized investment advice.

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

HARNS preserves inspected context and an explicit committed evidence set supporting or contradicting the research assessment. Final factual/numerical claims must reference approved evidence and pass applicable deterministic verification.

[DOMAIN_MODEL](DOMAIN_MODEL.md#29-evidence-item) owns evidence entities; [AI_AND_HARNESS](AI_AND_HARNESS.md#12-evidence-model) owns selection and verification. The purpose is to prevent an unsupported narrative assembled from unrelated features.

---

## 10. Memory and Historical Accountability

The full course MVP includes temporal data history, episodic research history and procedural workflow rules. [AI_AND_HARNESS](AI_AND_HARNESS.md#17-memory) owns these meanings and their temporal restrictions.

Stored historical results remain inspectable. [Replay policy](AI_AND_HARNESS.md#18-decision-log-and-replay) distinguishes view replay, deterministic recomputation and new AI reinterpretation. Automated later outcome/postmortem evaluation can follow post-course.

---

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

This topic is tracked in [post-MVP open questions](OPEN_QUESTIONS.md#post-mvp).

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

## Course Reference Alignment

Reviewed on 2026-10-21 using local read-only material under `local_reference/course/`. These files are supporting sources, ignored by Git; they are not dependencies of HARNS and are not redistributed with the repository. Filenames and section/page locators below allow contributors with the local material to check the interpretation.

The detailed integrated project specification defines HARNS course scope. Week 1/2/3 materials explain concepts and examples; earlier narrower/optional slide examples do not remove requirements explicitly present in the integrated specification. The six-stock challenge is a separate assignment reference. Any actual instructor change should be recorded before changing scope.

| Local source | Verified relevance |
|---|---|
| `Engineering Economics Project_2026_CSE-481.pdf` | §§5/34: 30-stock cohort, simplified sector map, membership checks and experiment freeze. §§7–18: technical families, four scenarios, fundamentals, macro, contextual evidence and historical verification. §§20–30: specialized roles, deterministic services, MCP, harness, three memory types, evidence, gates, review, replay, strategy variants and harness experiments. §§36–37: deliverables and quality. |
| `week_1_BIST_Python_MCP.pdf` | OHLCV, support/resistance/pivots, indicators, signal shifting, fundamentals, reusable trading rules and MCP; AI-use slide requires materially used prompts/outputs in the appendix. |
| `week_2 -BIST_Agentic_Harness_Lecture_Slides.pdf` | Result + Why + Risks + Human Review; state/tool permissions, specialized reasoning roles, deterministic workers, committed evidence, memory and safe failure. |
| `week_3 -BIST_Strategy_Lecture_Slides.pdf` | Common eight-part rule framework, market-regime behavior and cross-stock comparison. Strategy examples are teaching options, not additional mandatory HARNS scenarios. |
| `BIST_Algorithmic_Trading_Challenge_Revised.pdf` | Separate six-stock strategy assignment and per-stock comparison requirements; not a replacement course universe or universal sample-size threshold. |
| `scenario2_thyao_weekday_patterns.py`, `scenario3_technical_reversal_events_3_periods.py` | Read-only illustrations of calendar/event statistics and multiple time windows, not validated reusable implementation. [Research safeguards](RESEARCH_AND_BACKTESTING.md#37-course-examples-and-their-limits) identify interpretation risks. |

Course technical coverage includes SMA, EMA, KAMA, RSI, MACD, Bollinger Bands, ATR, Supertrend, Ichimoku, support/resistance and volume/turnover. The research document owns event families and evaluation detail.

The fundamental layer includes growth, profitability, leverage, liquidity, valuation and operating cash flow. Required macro context includes USD/TRY, EUR/TRY, domestic policy, Fed policy and TÜİK inflation. News and instructor-approved public speech remain timestamped context; numerical commentary claims require deterministic verification.

The full course output includes four scenario reports, rule-based strategy comparisons, benchmark/cost/OOS backtesting, MCP definitions, controlled specialized reasoning roles, stateful harness, evidence and gates, memory/replay, human review, harness experiments, a data dictionary, environment instructions, technical report and classroom demo.

No source access, historical coverage, instructor-approved video list, experiment dates or strategy profitability is claimed verified by reading these documents. These remain concrete [course-MVP decisions](OPEN_QUESTIONS.md#course-mvp).
