# HARNS — Roadmap

The [product checklist](product-checklist.md) owns task status. The
[resume page](resume.md) identifies the next session's starting point.

Owns sequencing and milestones. [VISION_SCOPE](scope.md) owns requirements; later capability ideas are not current implementation commitments.

See [current implementation queue](implementation-status.md) for the user-authorized
execution order and the subsequent desktop target.

## Planning Exit

Use the reconciled documentation and accepted [ADR records](../decisions/INDEX.md) as the implementation baseline. Resolve the relevant [OPEN_QUESTIONS](open-questions.md#course-mvp) before dependent work and obtain implementation approval before starting application code. Documentation reconciliation does not imply that the planned infrastructure or model is already deployed.

Accepted implementation direction: Python modular monolith and React desktop in one repository, provider-independent data, deterministic research, device-local SQLite metadata and immutable artifacts, and a HARNS-owned harness. [ADR 0008](../decisions/ADR-0008-local-first-monorepo.md) owns the workspace and repository decision.

The **group-developed LLM** is in course scope based on the user-reported announcement under [course-source alignment](scope.md#course-reference-alignment). The planned compliance path is fine-tuning an open-weight model for financial interpretation and evaluating it against its unchanged base model. This is distinct from optional future numerical prediction models.

Resolve Scenario 4 publication-history and course-policy questions alongside evaluation design. See the [source matrix](../domains/market-data/issuer-metrics.md#official-presentation-availability-acquisition-inventory) and the [open decisions](open-questions.md#course-mvp).

## Local Course LLM Track

**M-LLM — Produce a reproducible, testable group-developed financial LLM.** Follow the user-selected execution order: deterministic services/workflows first, then local model work. Training is an offline experiment; ordinary HARNS research runs call only a selected, versioned inference model.

1. Define bounded tasks: financial text/disclosure understanding, interpretation of supplied structured evidence, and handling missing/contradictory claims. Do not train the model to memorize live prices or substitute for Python calculations.
2. Inspect candidate datasets (for example, FinGPT, FinQA and Turkish KAP examples) for task fit, provenance, rights, annotation quality and duplicates. Create source-document-aware, where relevant time-aware, train/validation/held-out test splits **before** tuning.
3. Run an unchanged base-model baseline on a frozen evaluation set. Qwen3-4B-Instruct is the primary model candidate; continued tuning of BIST-Financial-Qwen-7B is an alternative only if weights, permissions, compute and baseline results justify it.
4. Fine-tune using a documented SFT + LoRA/QLoRA workflow if feasible on available GPU resources; record source model revision, training code/configuration, split manifests, adapter/checkpoint and failures. Do not assume free, persistent GPU access.
5. Compare base and fine-tuned outputs on the **same held-out tasks**, including factual support, numerical claim discipline, structured-output validity and uncertainty handling. Report regressions as well as improvements.
6. Expose the chosen version through the `LLMProvider` boundary for course integration. Use local MLX-LM training and fully local offline final inference; do not commit model weights or secrets to Git.

**Completion evidence:** a runnable model/adapter with reproducible training metadata, a frozen evaluation set, baseline-versus-tuned results and an endpoint or local serving procedure. [MODEL_TRAINING_AND_EVALUATION](../domains/harness/model-training-and-evaluation.md) owns the proposed training protocol; [AI_AND_HARNESS](../domains/harness/ai-policy.md#22-course-llm-development-and-future-machine-learning) owns runtime control.

## First Vertical Slice

**M1 — One reproducible sector catch-up event study from captured data to an inspectable deterministic report.**

This is a price/sector baseline, not completion of the full fundamental/macro/context-enhanced course scenario.

The implementation publishes local SQLite snapshot and run metadata with immutable capture, Parquet and report artifacts. Controlled catch-up supports the declared peer reference and explicit cutoff. For current scope and verified results, see [deterministic research](../domains/research/commands.md) and [acceptance evidence](course/deterministic-acceptance.md).

### M1 acceptance

Scheduled BIST sessions and half-days for the covered period use pinned reference evidence. Descriptive quarantine retains every exclusion and the parent snapshot. Strict acceptance still depends on compatible source coverage, identity, session-end and adjustment evidence. See [cohort readiness](course/data-readiness.md).

- Published inputs reload without refetching the provider; view replay shows the original artifacts when accessible. Cached/exported copies enable offline inspection, while inaccessible remote artifacts produce an explicit failure.
- Deterministic recomputation uses pinned inputs/configuration and reports reproducibility limits.
- Later bars cannot change an earlier event's detection.
- Return and benchmark calculations agree with small independently specified examples.
- Missing data, uncertain adjustment treatment and insufficient peers produce visible exclusions/blocked or inconclusive outcomes.
- SQLite and local artifact publication, retry and integrity checks prevent incomplete inputs appearing valid; use isolated test resources.
- Refetch produces a new snapshot; the old run retains its original references.
- Fixed-cohort and historical-coverage limitations appear in the report.

## Course MVP Expansion

Only start each dependent part after its input contracts and prerequisites are verified. **M-LLM follows the deterministic core** using local MLX-LM training; final inference must work offline.

| Milestone | Prerequisites and implementation scope | Completion evidence |
|---|---|---|
| M2 — Technical and calendar research | M1 data/evaluation/evidence path; add required indicators/event families incrementally, then Scenario 2 weekday/multi-day and Scenario 3 reversals, with detection-time safeguards and OOS/regime comparisons | Reproducible reports and temporal regression checks; no future-confirmed pivots masquerading as contemporaneous signals |
| M3 — Fundamentals, macro and context | Build on early source/publication checks and resolve [C4](open-questions.md#course-mvp); prefer KAP and official/free sources where feasible. Add canonical statements/revisions, publication calendars and accounting comparability before Scenario 4. Add TCMB/EVDS, TÜİK and Fed context, selected news and a small genuine, instructor-approved transcript/speech ingestion example with source/time verification. Enrich Scenario 1 | Scenario 4 post-disclosure report and complete four-scenario coverage; original source claims are distinct from verified financial facts |
| M4 — Reusable strategies and expanded historical verification | Existing data layers and event studies; define explicit rule variants A–E, sizing/fill/risk/cost assumptions and shared benchmark/OOS metrics. Evaluate a bounded vectorbt adapter subject to licensing, compatibility and [independent validation](../domains/research/methodology.md#backtest-implementation); keep descriptive event studies deterministic | Comparable variant previews, event/trade logs, costs, risk and failure reporting; no claim of guaranteed profitability |
| M5 — Controlled harness and course integration | Existing deterministic use cases and minimal gates plus the M-LLM model artifact; expand evidence selection/verification, independent state axes and append-only run events. Integrate a model-independent gateway for both base and group-tuned versions, with pinned model IDs, original-input/output capture, review and replay. Expose approved operations through MCP; add only the necessary demo interface | Invalid calls/stage skips blocked; factual AI claims verified; model identity and failures are recorded; review cannot change measured assessment; replay guarantees demonstrated |
| M6 — Course completion and experiments | Complete M1–M5 and M-LLM; report **two separate comparisons**: base versus fine-tuned model on held-out tasks, and isolated harness experiments A–E on fixed inputs. Document limitations, training provenance, AI-assisted development and source permissions | Deliverables below, training/evaluation evidence, reproducibility/safety comparisons and classroom demonstration |

These milestones group work, not large single changes. Minimal evidence, data gates and run metadata begin in M1; M5 expands them rather than retrofitting correctness after research is finished. The full course uses the instructor's 30-stock cohort with recorded coverage/exclusions, not only the initial subset. The course workspace is device-local.

Read [weekday analysis](../domains/research/events/weekday-analysis.md) and the [technical catalogue](../domains/research/events/technical-events.md) for measurement contracts. The [MCP surface](../domains/harness/mcp-tools.md) supports both study kinds. Remaining statistical, source and delivery evidence is tracked in [implementation status](implementation-status.md).

Rule variants A–E belong to [research policy](../domains/research/methodology.md#28-course-strategy-variants). Harness experiments A–E are a different comparison, owned by [AI_AND_HARNESS](../domains/harness/ai-policy.md#28-course-harness-experiments). Base-versus-fine-tuned LLM evaluation is a **third, separate** comparison and must not be used to claim a harness improvement.

## Full Course MVP

The [course specification alignment](scope.md#course-reference-alignment) establishes the completion scope. The course submission target is **November 30, 2026**, as supplied by the user. Institutional confirmation, submission time and format remain open in [C21](open-questions.md#course-mvp). Required deliverables:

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

Hosted collaboration remains a separate product decision.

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
and fundamental-change assessment remain incomplete. See [issuer-measurement limits](../domains/market-data/issuer-metrics.md).
Canonical facts, broader coverage, accounting/
revision compatibility, comparable ratios, complete Scenario 4 and strict eligibility remain
pending. A pure price-reaction core and stored CLI pilot over pinned KAP/price artifacts
are implemented/tested. Strict mode blocks unverified inputs; explicit descriptive clocks
permit conditional measurements without upgrading the imported evidence's eligibility.
See [measurement contract](../domains/research/methodology.md#implemented-disclosure-price-reaction-core) and
[source/access limits and next steps](../domains/market-data/disclosure-evidence.md); C4 remains open.

Update sequencing when a prerequisite fails, a course requirement changes or a deferred capability becomes concrete. Link the decision and affected contract, preserving the accepted ADRs and dataset-publication guarantees. Do not replace missing data with invented assumptions to keep a milestone on schedule.

**Phase 3 implementation update (2026-11-17):** Daily Yahoo acquisition, immutable
in-memory library captures, canonical conversion, quality diagnostics, bounded retries,
compatible fallback, simulator tests and a live CLI are implemented. Limited live
THYAO.IS and XU100.IS checks succeeded. Official calendars, verified corporate-action
history, original publication timing and second-provider entitlements remain unresolved;
these outputs are not point-in-time research-ready. Local persistence is implemented;
publication quality gates and shared/reference integration remain required.
