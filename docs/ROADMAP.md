# HARNS — Roadmap

**Status:** Phases 1–3 and a bounded local snapshot/catch-up/replay path implemented; M1 research-readiness work pending

Owns sequencing and milestones. [VISION_SCOPE](VISION_SCOPE.md) owns requirements; later capability ideas are not current implementation commitments.

## Planning Exit

Use the reconciled documentation and accepted [ADR records](adr/README.md) as the implementation baseline. Resolve the relevant [OPEN_QUESTIONS](OPEN_QUESTIONS.md#course-mvp) before dependent work and obtain implementation approval before starting application code. Documentation reconciliation does not imply that the planned infrastructure or model is already deployed.

Accepted implementation direction: Python modular monolith; provider-independent canonical data; deterministic research; shared PostgreSQL metadata and private immutable raw/Parquet artifacts; HARNS-owned harness, evidence, review and replay; and a replaceable LLM endpoint. Supabase is the preferred managed-storage option, contingent on free-tier capacity, access control and backup feasibility. [ADR 0003](adr/0003-local-storage-and-immutable-dataset-publication.md) already records this storage direction; no replacement ADR is required.

The **group-developed LLM** is in course scope based on the user-reported announcement under [course-source alignment](VISION_SCOPE.md#course-reference-alignment). The planned compliance path is fine-tuning an open-weight model for financial interpretation and evaluating it against its unchanged base model. This is distinct from optional future numerical prediction models.

Begin Scenario 4 source/publication-history feasibility and course-policy clarification alongside M1 and M-LLM, not after technical research is complete. Define experiment inputs and acceptance checks early; implement only the contracts and fixtures needed by each slice. Minimal run state, evidence and gates start in M1 and expand in M5. These prerequisites remain unverified.

## Parallel Course LLM Track

**M-LLM — Produce a reproducible, testable group-developed financial LLM.** Begin this work alongside M1 rather than waiting for M1–M4 to finish. Training is an offline experiment; ordinary HARNS research runs call only a selected, versioned inference model.

1. Define bounded tasks: financial text/disclosure understanding, interpretation of supplied structured evidence, and handling missing/contradictory claims. Do not train the model to memorize live prices or substitute for Python calculations.
2. Inspect candidate datasets (for example, FinGPT, FinQA and Turkish KAP examples) for task fit, provenance, rights, annotation quality and duplicates. Create source-document-aware, where relevant time-aware, train/validation/held-out test splits **before** tuning.
3. Run an unchanged base-model baseline on a frozen evaluation set. Qwen3-4B-Instruct is the primary model candidate; continued tuning of BIST-Financial-Qwen-7B is an alternative only if weights, permissions, compute and baseline results justify it.
4. Fine-tune using a documented SFT + LoRA/QLoRA workflow if feasible on available GPU resources; record source model revision, training code/configuration, split manifests, adapter/checkpoint and failures. Do not assume free, persistent GPU access.
5. Compare base and fine-tuned outputs on the **same held-out tasks**, including factual support, numerical claim discipline, structured-output validity and uncertainty handling. Report regressions as well as improvements.
6. Expose the chosen version through the `LLMProvider` boundary for course integration. Prefer authenticated shared remote inference for both contributors when feasible, with a documented local fallback; do not commit model weights or secrets to Git.

**Completion evidence:** a runnable model/adapter with reproducible training metadata, a frozen evaluation set, baseline-versus-tuned results and an endpoint or local serving procedure. [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md) owns the proposed training protocol; [AI_AND_HARNESS](AI_AND_HARNESS.md#22-course-llm-development-and-future-machine-learning) owns runtime control.

## First Vertical Slice

**M1 — One reproducible sector catch-up event study from captured data to an inspectable deterministic report.**

This is a price/sector baseline, not completion of the full fundamental/macro/context-enhanced course scenario.

Work in this dependency order:

1. **Phase 1 — Project Foundation (implemented 2026-11-16):** installable `src/harns` package, locked Python/development environment, environment-based configuration, JSON logging, CLI smoke check, offline tests and CI checks. See [development setup and verification](DEVELOPMENT.md#local-development-commands). Shared-service credentials are deferred until the corresponding integration; this phase needs none.
2. **Reference/time/storage foundation:** Phase 2 instrument IDs, dated aliases, system/custom universe revisions and frozen selections are implemented in memory (2026-11-17). Verified cohort bindings/sector versions, bar/session policy, PostgreSQL persistence, private artifact-store contracts and durable immutable snapshot publication remain. Test interrupted uploads and concurrent metadata access during persistence work without assuming distributed transactions.
3. **Market-data acquisition:** verify permitted Yahoo/yfinance access for historical BIST data, then implement source capture, normalization, validation and immutable published daily data plus XU100 benchmark. Begin with a declared subset of the instructor cohort containing usable peer groups.
4. **Minimal research prerequisites:** returns/relative performance, event detection contract, isolated forward-outcome evaluation, benchmark alignment, overlap/OOS/sample reporting, evidence IDs and basic quality/research gates.
5. **One scenario end-to-end:** frozen question/parameters -> snapshot inputs -> eligible sector peers -> lag events -> historical relative-return measurements -> supporting/contradicting evidence -> report and stored run metadata.

Do not build every technical indicator before this scenario. A trading simulation or AI explanation is not required for the first slice.

**Next bounded implementation phase:** Phase 4 — Storage & Research History. Phase 3 acquisition hardening and the cohort coverage probe are complete; see DATA_AND_PROVENANCE for unresolved research-readiness gates. Resolve the relevant source-access, identity and time-policy prerequisites before calling data research-ready. Phase 4 will implement PostgreSQL persistence and historical snapshot storage. Phase 3 adapters may be developed and tested before durable publication exists, but completing the M1 published research path still requires that persistence. Phases 1–2 do not complete M1 or verify providers, current index membership, storage or model integration.

### M1 acceptance

The local implementation in [DETERMINISTIC_RESEARCH](DETERMINISTIC_RESEARCH.md) supplies
PostgreSQL snapshot/completed-run metadata, immutable local source/Parquet/report artifacts,
explicit strict-data blocks, descriptive price-only catch-up measurements and replay.
It does not complete Phase 4 or M1. Scheduled BIST dates/half-days for 2024–2026 have a
pinned annual-notice reference, used independently of provider labels. Explicit missing-OHLC
quarantine supports descriptive valid-window research with immutable parent/exclusion
lineage; it does not repair upstream gaps or grant historical eligibility. Next: establish
permitted complete source data, exceptional closures, session-end/adjustment and identity semantics, then finish
shared storage/reference integration and the complete
scenario evidence/evaluation requirements below.

- Published inputs reload without refetching the provider; view replay shows the original artifacts when accessible. Cached/exported copies enable offline inspection, while inaccessible remote artifacts produce an explicit failure.
- Deterministic recomputation uses pinned inputs/configuration and reports reproducibility limits.
- Later bars cannot change an earlier event's detection.
- Return and benchmark calculations agree with small independently specified examples.
- Missing data, uncertain adjustment treatment and insufficient peers produce visible exclusions/blocked or inconclusive outcomes.
- PostgreSQL/remote-artifact publication, retry and integrity checks prevent incomplete inputs appearing valid; use isolated test resources.
- Refetch produces a new snapshot; the old run retains its original references.
- Fixed-cohort and historical-coverage limitations appear in the report.

## Course MVP Expansion

Only start each dependent part after its input contracts and prerequisites are verified. **M-LLM progresses in parallel**; its inference adapter is integrated into the harness after the first working deterministic research path.

| Milestone | Prerequisites and implementation scope | Completion evidence |
|---|---|---|
| M2 — Technical and calendar research | M1 data/evaluation/evidence path; add required indicators/event families incrementally, then Scenario 2 weekday/multi-day and Scenario 3 reversals, with detection-time safeguards and OOS/regime comparisons | Reproducible reports and temporal regression checks; no future-confirmed pivots masquerading as contemporaneous signals |
| M3 — Fundamentals, macro and context | Build on early source/publication checks and resolve [C4](OPEN_QUESTIONS.md#course-mvp); prefer KAP and official/free sources where feasible. Add canonical statements/revisions, publication calendars and accounting comparability before Scenario 4. Add TCMB/EVDS, TÜİK and Fed context, selected news and a small genuine, instructor-approved transcript/speech ingestion example with source/time verification. Enrich Scenario 1 | Scenario 4 post-disclosure report and complete four-scenario coverage; original source claims are distinct from verified financial facts |
| M4 — Reusable strategies and expanded historical verification | Existing data layers and event studies; define explicit rule variants A–E, sizing/fill/risk/cost assumptions and shared benchmark/OOS metrics. Evaluate a bounded vectorbt adapter subject to licensing, compatibility and [independent validation](RESEARCH_AND_BACKTESTING.md#backtest-implementation); keep descriptive event studies deterministic | Comparable variant previews, event/trade logs, costs, risk and failure reporting; no claim of guaranteed profitability |
| M5 — Controlled harness and course integration | Existing deterministic use cases and minimal gates plus the M-LLM model artifact; expand evidence selection/verification, independent state axes and append-only run events. Integrate a model-independent gateway for both base and group-tuned versions, with pinned model IDs, original-input/output capture, review and replay. Expose approved operations through MCP; add only the necessary demo interface | Invalid calls/stage skips blocked; factual AI claims verified; model identity and failures are recorded; review cannot change measured assessment; replay guarantees demonstrated |
| M6 — Course completion and experiments | Complete M1–M5 and M-LLM; report **two separate comparisons**: base versus fine-tuned model on held-out tasks, and isolated harness experiments A–E on fixed inputs. Document limitations, training provenance, AI-assisted development and source permissions | Deliverables below, training/evaluation evidence, reproducibility/safety comparisons and classroom demonstration |

These milestones group work, not large single changes. Minimal evidence, data gates and run metadata begin in M1; M5 expands them rather than retrofitting correctness after research is finished. The full course uses the instructor's 30-stock cohort with recorded coverage/exclusions, not only the initial subset. The shared database and artifact store are infrastructure choices, not a multi-user SaaS commitment.

Scenario 2 has a bounded pure calculation core and stored single-snapshot CLI workflow
for Wednesday-selected Mon–Wed declines, Thu–Fri outcomes and separate
IS/OOS/unconditional summaries. Calendar/price gaps, quality gates and cost-sensitivity
limits are explicit; immutable reports support retry/replay. It does not complete M2:
MCP composition, multi-stock/regime comparisons and statistics remain. Scenario 3 has a
lower-band pilot: causal indicators, two combined cohorts and gap-aware 1/3/5/10
session endpoint measurements with a pinned-snapshot stored CLI workflow/replay. Remaining
event families, MCP and robust statistical/regime evaluation are pending.
See [calculation contract](RESEARCH_AND_BACKTESTING.md#implemented-weekday-calculation-core)
and [executed checks](DEVELOPMENT.md#weekday-calculation-verification--2026-11-19).

Rule variants A–E belong to [research policy](RESEARCH_AND_BACKTESTING.md#28-course-strategy-variants). Harness experiments A–E are a different comparison, owned by [AI_AND_HARNESS](AI_AND_HARNESS.md#28-course-harness-experiments). Base-versus-fine-tuned LLM evaluation is a **third, separate** comparison and must not be used to claim a harness improvement.

## Full Course MVP

The [course specification alignment](VISION_SCOPE.md#course-reference-alignment) establishes the completion scope. The course submission target is **November 30, 2026**, as supplied by the user. Institutional confirmation, submission time and format remain open in [C21](OPEN_QUESTIONS.md#course-mvp). Required deliverables:

- Python source/notebooks, dependency/environment instructions and collaborative setup;
- fixed study universe, sector map and data dictionary;
- four scenario reports covering the required technical, fundamental and historical analysis;
- macro/news/speech integration with timestamps and provenance;
- reusable rule-based strategy variants, benchmark/cost/OOS results and risk metrics;
- an independently developed/evaluated fine-tuned open-weight LLM, preserved dataset/training metadata and base-model baseline;
- approved MCP tools and a HARNS-owned stateful harness;
- specialized interpretation roles over deterministic services;
- observed/committed evidence, quality/risk gates and safe outcomes;
- temporal/episodic/procedural memory, human review and decision-log/replay demonstration;
- isolated harness experiments, separate model-evaluation results, technical report and classroom demo.

A weak or failed hypothesis is a valid research result. Missing required source coverage must be disclosed and resolved through an approved course scope/source decision; it cannot be hidden behind "MVP complete."

## Post-Course Capability Backlog

This is an unordered capability backlog. Start a capability only when usage and data access justify it; do not prebuild its infrastructure.

| Capability area | Possibilities |
|---|---|
| Broader research coverage | Wider BIST coverage/history; U.S. equities such as NVDA/AAPL; crypto; FX; gold/commodities; ETFs/funds |
| Personal research workspace | Watchlists, company/asset pages, richer charts, comparison views and natural-language financial assistant |
| Ongoing research | Scheduled research, alerts, automated approved-channel YouTube/video discovery and lawful transcript processing, source-aware RAG, richer context ingestion and outcome/postmortem journal |
| Personal finance context | Portfolio tracking, accounting, exposure and rebalancing analysis; manual/imported transactions or read-only account synchronization |
| Simulation | Paper trading after explicit account/simulation boundaries are understood |
| Optional analytics | ML ranking/regime/probability models evaluated against deterministic baselines |
| Delivery/runtime | Optional centralized HARNS API/UI, additional model adapters (GPT/Claude for personal use), background processing or an agent runtime only when concrete needs justify them |

Market additions supply providers, mappings, capabilities and market policies. Portfolio/account state stays outside research/backtest state. Real execution has no current implementation plan and requires a separate deliberate scope/security decision.

Shared PostgreSQL and private object storage are part of the near-term collaboration direction; this does not imply microservices, Kafka, a production SaaS deployment, a complex agent framework or a vector database. No OpenBB/FinRobot/TradingAgents dependency is required by the roadmap.

## Roadmap Maintenance

Scenario 4 source feasibility has a bounded offline KAP financial-disclosure evidence
importer. Two rendered filing shapes are tested; exact bytes, source-local time labels,
per-table unit/scope and ordered raw cells are preserved. A bounded two-statement,
seven-concept monetary profile extracts source-reported observations with exact units,
dated contexts and explicit exclusions.
Derived operating/net profit margins preserve their input observations; numeric period
differences remain blocked by default or explicitly descriptive within a filing.
A separate source-claim API computes issuer-defined EBITDA margins and guards twelve-month
leverage, preserving reported ratios separately. Automatic PDF extraction, independently
reconciled definitions, historical selection and complete Scenario 4 integration remain pending;
A strict offline JSON/source import command makes this API accessible without a custom
Python script. Optional disclosure attachments verify the source chain by read-only
replay and gate values under explicit source-time/issuer assumptions; strict eligibility
and fundamental-change assessment remain incomplete. See [issuer-measurement limits](ISSUER_METRICS.md).
Canonical facts, broader coverage, accounting/
revision compatibility, comparable ratios, complete Scenario 4 and strict eligibility remain
pending. A pure price-reaction core and stored CLI pilot over pinned KAP/price artifacts
are implemented/tested. Strict mode blocks unverified inputs; explicit descriptive clocks
permit conditional measurements without upgrading the imported evidence's eligibility.
See [measurement contract](RESEARCH_AND_BACKTESTING.md#implemented-disclosure-price-reaction-core) and
[source/access limits and next steps](DISCLOSURE_EVIDENCE.md); C4 remains open.

Update sequencing when a prerequisite fails, a course requirement changes or a deferred capability becomes concrete. Link the decision and affected contract, preserving the accepted ADRs and dataset-publication guarantees. Do not replace missing data with invented assumptions to keep a milestone on schedule.

**Phase 3 implementation update (2026-11-17):** Daily Yahoo acquisition, immutable
in-memory library captures, canonical conversion, quality diagnostics, bounded retries,
compatible fallback, simulator tests and a live CLI are implemented. Limited live
THYAO.IS and XU100.IS checks succeeded. Official calendars, verified corporate-action
history, original publication timing and second-provider entitlements remain unresolved;
these outputs are not point-in-time research-ready. Phase 4 persistence is the next
implementation boundary, with publication quality gates still required.
