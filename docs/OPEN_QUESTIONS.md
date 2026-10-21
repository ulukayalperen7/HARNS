# HARNS — Open Questions

**Status:** Reconciled unresolved-decision register

This file owns unresolved decisions only. Accepted policy belongs to the authoritative documents linked from [documentation ownership](DEVELOPMENT.md#documentation-ownership). An open item is not permission to implement it.

Time visibility, listing identity, PriceBar semantics, snapshot identity/publication, initial return/corporate-action treatment, calendar/timezone policy and frozen course-cohort/sector-map policy are now defined in [DATA_AND_PROVENANCE](DATA_AND_PROVENANCE.md). Their concrete inputs and provider feasibility still need verification at the points below.

## Course MVP

| ID | Remaining question / required decision | Resolve before |
|---|---|---|
| C1 | What exact experiment period and first-slice subset will be used? Freeze the supplied 30-stock cohort/sector map for that period, record membership-check evidence and any explicit approved peer extensions; how will sparse peer groups limit conclusions? | Reference data and first scenario configuration |
| C2 | Can the initial market-data acquisition supply permitted source capture, verified daily sessions/units, compatible XU100 basis, usable action factors and identity history? What exclusions or approved source alternative are necessary? | Provider and normalization work |
| C3 | How will official BIST calendar/session notices be acquired and captured for the chosen period, including exceptional closures/half-days? Which implementation mechanism will enforce the settled timezone/calendar policy? | Session-aware ingestion |
| C4 | Which permitted Fintables/publication source path provides original fundamental facts, disclosure timestamps and revisions? What approved alternative or course adjustment is needed if point-in-time coverage is unavailable? | Fundamental-data work; Scenario 4 depends on this |
| C5 | Which exact macro series and releases are available with usable historical versions, including FX, domestic rates, Fed policy and inflation? | Macro integration |
| C6 | What scenario parameters, horizons, chronological split dates, peer/event-count criteria, uncertainty method and assessment-strength rules will be frozen? No universal statistical threshold is selected. | Each scenario's evaluation; first slice needs its own values |
| C7 | What first strategy rules/variants, sizing, tradability, stop/gap rules, capital limits, costs/slippage and benchmark portfolio assumptions will be used? | Position-based backtests; event-study-only M1 does not require these |
| C8 | Which Python version/environment approach and first DataFrame/verification tools will be used? Does anything justify more than one DataFrame library? | Approved implementation setup; no packages selected in this reconciliation |
| C9 | Which first LLM provider/model meets structured-output, cost, latency and data-handling needs? What bounded call/retry limits and comparison configuration will be used? | AI integration; fallback providers are not required initially |
| C10 | Which minimum CLI/demo interface is sufficient? Is a local web layer needed for the course, and does it actually require an API? | Demo interface work |
| C11 | Which permitted news sources and instructor-approved videos/segments will be used? What transcript acquisition/failure policy, source metadata, deduplication and temporal filtering are needed? | Context ingestion |
| C12 | How will source reliability be represented at source/item level, and who may override it? Which claim types/rounding tolerances and evidence-selection criteria are required by each scenario? | Context commitment and explanation verification |
| C13 | Which final human-review actions and notes are needed? How should optional modify/ignore actions map to the settled append-only/linked-run behavior? | Human-review interface |
| C14 | What fixed questions/datasets, model settings and scoring rubric will be used for harness experiments A–E? How will permitted materially used prompts/outputs be preserved for the course appendix? | Harness experiment/report work |
| C15 | Does the instructor require the separate six-stock trading challenge as an additional HARNS deliverable? Its local assignment rules are verified, but inclusion in the integrated project is not established. | Course deliverable freeze; do not replace the 30-stock cohort |

C1–C3 and the first-slice parts of C6/C8 are practical prerequisites for dependent core work. They do not reopen the accepted architecture or require resolving all later MVP questions before a small approved slice.

Provider availability, access rights, actual historical coverage and current instrument/index membership have not been established merely by reading the course material. Failed feasibility must lead to an explicit scope/source decision, not fabricated data.

## Post-MVP

| ID | Deferred question |
|---|---|
| P1 | Personal transactions: manual entry, statement import or later synchronization; how to link multiple actual actions to research without inferring trades from acceptance? |
| P2 | Portfolio/accounting: timing, multiple accounts, cash/cost basis, realized/unrealized performance, FX valuation, exposure and rebalancing analysis |
| P3 | Broker/exchange account integration: supported read-only sources, reconciliation/deduplication and paper-trading sequence; no broker abstraction now |
| P4 | ML: first justified problem, framework, feature/training/model versions and evaluation artifacts after deterministic baselines |
| P5 | Agent framework/runtime: whether it improves orchestration/tracing while retaining HARNS-owned state, permissions and gates |
| P6 | Rich UI/desktop workspace: frontend approach, charts, asset pages and natural-language assistant |
| P7 | API/hosted mode: need, use cases and access controls; revisit earlier only if the minimal course UI requires it |
| P8 | Background/event processing: scheduling, durable events, retries and concurrency only when demanded; no standalone Kafka decision |
| P9 | Database evolution: measured concurrency/deployment needs and migration cost; initial SQLite/Parquet/source captures remain settled |
| P10 | Optional analytical query engine: whether real Parquet query needs justify DuckDB rather than the selected first DataFrame path |
| P11 | Live and additional-market data: providers, licensing, latency/availability semantics and market-specific requirements |
| P12 | X/social media and richer context: access, curated sources, reliability and verifiable claims |
| P13 | Alerts: triggers, required research validation, channels and throttling |
| P14 | Outcome/postmortem journal: future evaluation horizons, scenario metrics, scheduling and regime-aware review; distinct from MVP event-study horizons |
| P15 | Public/open-source release: timing, license, permitted data/configuration publication and exclusion of personal components |
| P16 | Optional resilience: multi-provider LLM/data fallback or local speech-to-text, only if usage justifies it |
| P17 | Cross-market sector taxonomy and fuller historical membership: sources, mapping and coverage beyond the frozen course experiment |

Watchlists, funds and other future capabilities remain in the [roadmap backlog](ROADMAP.md#post-course-capability-backlog); they are not current architecture obligations.

## Maintenance

Review this register before dependent work, after contributor/instructor clarification and when a deferred capability becomes active. On resolution, move the decision to its authoritative document, link an ADR when warranted and remove the unresolved entry.

HARNS remains the working name. Naming is not an architecture blocker. Review scheduling is maintenance guidance, not a product question.
