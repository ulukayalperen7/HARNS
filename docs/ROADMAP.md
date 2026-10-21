# HARNS — Roadmap

**Status:** Reconciled planning baseline; ready for ADR review

Owns sequencing and milestones. [VISION_SCOPE](VISION_SCOPE.md) owns requirements; later capability ideas are not current implementation commitments.

## Planning Exit

Review this reconciled baseline and the mature [ADR candidates](adr/README.md). Resolve the concrete prerequisites for the next slice from [OPEN_QUESTIONS](OPEN_QUESTIONS.md#course-mvp), then obtain implementation approval.

Accepted direction remains Python, modular monolith, provider-independent canonical data, deterministic research, SQLite/Parquet/source captures, HARNS-owned controls, evidence, review and replay. No application implementation is authorized by this documentation update.

## First Vertical Slice

**M1 — One reproducible sector catch-up event study from captured data to an inspectable deterministic report.**

This is a price/sector baseline, not completion of the full fundamental/macro/context-enhanced course scenario.

Work in this dependency order:

1. **Minimal repository/Python foundation, when approved:** select environment/dependency tools, establish a minimal package and verification workflow. Create only boundaries used in this slice.
2. **Reference/time/storage foundation:** instrument IDs, aliases, frozen cohort/sector versions, bar/session policy, snapshot manifest/publication and artifact references.
3. **Market-data acquisition:** one verified provider path, source capture, normalization, validation and published immutable daily data plus XU100 benchmark. Begin with a declared subset of the instructor cohort containing usable peer groups.
4. **Minimal research prerequisites:** returns/relative performance, event detection contract, isolated forward-outcome evaluation, benchmark alignment, overlap/OOS/sample reporting, evidence IDs and basic quality/research gates.
5. **One scenario end-to-end:** frozen question/parameters -> snapshot inputs -> eligible sector peers -> lag events -> historical relative-return measurements -> supporting/contradicting evidence -> report and stored run metadata.

Do not build every technical indicator before this scenario. A trading simulation or AI explanation is not required for the first slice.

### M1 acceptance

- Stored inputs reload offline; view replay displays the original artifacts.
- Deterministic recomputation uses pinned inputs/configuration and reports reproducibility limits.
- Later bars cannot change an earlier event's detection.
- Return and benchmark calculations agree with small independently specified examples.
- Missing data, uncertain adjustment treatment and insufficient peers produce visible exclusions/blocked or inconclusive outcomes.
- Snapshot retry/integrity behavior prevents incomplete inputs appearing valid.
- Refetch produces a new snapshot; the old run retains its original references.
- Fixed-cohort and historical-coverage limitations appear in the report.

## Course MVP Expansion

Only start each part after its input contracts and prerequisites are verified.

| Milestone | Prerequisites and implementation scope | Completion evidence |
|---|---|---|
| M2 — Technical and calendar research | M1 data/evaluation/evidence path; add required indicators/event families incrementally, then Scenario 2 weekday/multi-day and Scenario 3 reversals, with detection-time safeguards and OOS/regime comparisons | Reproducible reports and temporal regression checks; no future-confirmed pivots masquerading as contemporaneous signals |
| M3 — Fundamentals, macro and context | Verify permitted source access and historical release coverage; add canonical statements/revisions, publication calendars and period/accounting comparability before Scenario 4. Add FX/rates/inflation, official disclosures, selected news and instructor-approved speech with source/time verification. Enrich Scenario 1 with these inputs | Scenario 4 post-disclosure report and the complete four-scenario coverage; contextual claims remain distinguishable from measured facts |
| M4 — Reusable strategies and expanded historical verification | Existing data layers and event studies; define explicit rule variants A–E, sizing/fill/risk/cost assumptions and shared benchmark/OOS metrics | Comparable variant previews, event/trade logs, costs, risk and failure reporting; no claim of guaranteed profitability |
| M5 — Controlled harness and course integration | Existing deterministic use cases and minimal gates; expand evidence selection/verification, implement the independent state axes and append-only run events, then one LLM gateway with specialized reasoning roles, original-input/output capture, review and replay. Expose approved operations through MCP; add the minimum demo interface | Invalid calls/stage skips blocked; factual AI claims verified; review cannot change measured assessment; replay guarantees demonstrated |
| M6 — Course completion and experiments | Complete M1–M5; run isolated harness experiments A–E on fixed inputs; document limitations, AI assistance and source permissions | Deliverables below plus reproducibility/safety comparisons and classroom demonstration |

These milestones group work, not large single changes. Minimal evidence, data gates and run metadata begin in M1; M5 expands them rather than retrofitting correctness after research is finished. The full course uses the instructor's 30-stock cohort with recorded coverage/exclusions, not only the initial subset.

Rule variants A–E belong to [research policy](RESEARCH_AND_BACKTESTING.md#28-course-strategy-variants). Harness experiments A–E are a different comparison, owned by [AI_AND_HARNESS](AI_AND_HARNESS.md#28-course-harness-experiments).

## Full Course MVP

The [course specification alignment](VISION_SCOPE.md#course-reference-alignment) establishes the completion scope:

- Python source/notebooks and environment instructions;
- fixed study universe, sector map and data dictionary;
- four scenario reports covering the required technical, fundamental and historical analysis;
- macro/news/speech integration with timestamps and provenance;
- reusable rule-based strategy variants, benchmark/cost/OOS results and risk metrics;
- approved MCP tools and a HARNS-owned stateful harness;
- specialized interpretation roles over deterministic services;
- observed/committed evidence, quality/risk gates and safe outcomes;
- temporal/episodic/procedural memory, human review and decision-log/replay demonstration;
- isolated harness experiments, technical report and classroom demo.

A weak or failed hypothesis is a valid research result. Missing required source coverage must be disclosed and resolved through an approved course scope/source decision; it cannot be hidden behind "MVP complete."

## Post-Course Capability Backlog

This is an unordered capability backlog. Start a capability only when usage and data access justify it; do not prebuild its infrastructure.

| Capability area | Possibilities |
|---|---|
| Broader research coverage | Wider BIST coverage/history; U.S. equities such as NVDA/AAPL; crypto; FX; gold/commodities; ETFs/funds |
| Personal research workspace | Watchlists, company/asset pages, richer charts, comparison views and natural-language financial assistant |
| Ongoing research | Scheduled research, alerts, richer context ingestion and outcome/postmortem journal |
| Personal finance context | Portfolio tracking, accounting, exposure and rebalancing analysis; manual/imported transactions or read-only account synchronization |
| Simulation | Paper trading after explicit account/simulation boundaries are understood |
| Optional analytics | ML ranking/regime/probability models evaluated against deterministic baselines |
| Delivery/runtime | Hosted/API mode, background processing or an agent runtime only when concrete needs justify them |

Market additions supply providers, mappings, capabilities and market policies. Portfolio/account state stays outside research/backtest state. Real execution has no current implementation plan and requires a separate deliberate scope/security decision.

No microservices, Kafka, PostgreSQL migration, advanced UI, agent framework or vector database is implied by this backlog.

## Roadmap Maintenance

Update sequencing when a prerequisite fails, a course requirement changes or a deferred capability becomes concrete. Link the decision and affected contract. Do not replace missing data with invented assumptions to keep a milestone on schedule.
