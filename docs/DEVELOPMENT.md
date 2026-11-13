# HARNS — Development

**Status:** Reconciled planning baseline; implementation and feasibility checks remain pending

Owns contributor, Git, testing, review and documentation-maintenance workflow.

## 1. Purpose

This document defines how HARNS will be developed collaboratively and safely.

It focuses on repository workflow, contributor ownership, shared development infrastructure, code quality, reviews, tests, documentation, architectural decisions, and change discipline.

HARNS is intended to be a long-lived project, so development practices should optimize for understandability and reproducibility rather than short-term code volume.

---

## 2. Development Principles

1. Understand before implementing.
2. Prefer small, reviewable changes.
3. Keep module boundaries explicit.
4. Do not hide architectural decisions inside code.
5. Write generic reusable logic instead of stock-specific duplication.
6. Do not over-engineer features that are not required yet.
7. Preserve reproducibility.
8. Treat financial correctness as a first-class engineering concern.
9. Never commit secrets.
10. Every important research result should be testable and explainable.
11. Prefer low-cost, open-source and legally accessible dependencies without compromising correctness.
12. Separate the course model-development deliverable from the AI coding tools used by contributors.

---

## 3. Current Development Phase

The documentation is reconciled for implementation preparation. The initial ADRs and module boundaries exist, but source code and integration tests must not be described as implemented until verified.

The **current course priority** is a working, reproducible BIST research slice and a demonstrably group-developed, evaluated open-weight LLM. The own-LLM scope follows the user-reported announcement under [course-source alignment](VISION_SCOPE.md#course-reference-alignment); fine-tuning is the proposed implementation path. The course specification still calls for the four research scenarios and controlled harness experiments.

Resolve only the prerequisites needed by each approved implementation slice, without blocking it on every possible future decision. Refer to [ROADMAP](ROADMAP.md) for dependency order and acceptance criteria.

Current documentation set:

```text
README.md
docs/
  VISION_SCOPE.md
  ARCHITECTURE.md
  DOMAIN_MODEL.md
  DATA_AND_PROVENANCE.md
  RESEARCH_AND_BACKTESTING.md
  AI_AND_HARNESS.md
  DEVELOPMENT.md
  ROADMAP.md
  OPEN_QUESTIONS.md
  MODEL_TRAINING_AND_EVALUATION.md
  adr/
```

### Documentation Ownership

Each contract has one authoritative owner. Elsewhere, summarize its purpose and link to that owner instead of maintaining another schema/state list.

| Document | Owns |
|---|---|
| [VISION_SCOPE](VISION_SCOPE.md) | Goals, course/personal scope, non-goals and course-source alignment |
| [ARCHITECTURE](ARCHITECTURE.md) | Module ownership and inward dependencies |
| [DOMAIN_MODEL](DOMAIN_MODEL.md) | Canonical terminology and conceptual entities |
| [DATA_AND_PROVENANCE](DATA_AND_PROVENANCE.md) | Data contracts, time, provenance, snapshots and storage policy |
| [RESEARCH_AND_BACKTESTING](RESEARCH_AND_BACKTESTING.md) | Scenario/strategy/evaluation methodology |
| [AI_AND_HARNESS](AI_AND_HARNESS.md) | Harness states, controlled LLM use, agents, evidence workflow, verification, memory and replay |
| [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md) | Proposed course LLM protocol: tasks, datasets, rights, training versions, held-out evaluation and baseline comparisons |
| [ROADMAP](ROADMAP.md) | Dependencies, milestones and deferred capability backlog |
| [DEVELOPMENT](DEVELOPMENT.md) | Contributor, Git, review, verification and maintenance workflow |
| [OPEN_QUESTIONS](OPEN_QUESTIONS.md) | Unresolved decisions and their decision deadlines |
| [ADR process](adr/README.md) | Accepted decision records and their consequences |

`README.md` is the entry point, not a second specification. ADRs explain why a significant decision was accepted; the owning document describes the current contract. Third-party reuse follows [dependency discipline](#28-dependency-discipline); no additional catalog is required for implementation preparation.

### Local Course References

`/local_reference/` is Git-ignored. Treat course originals/scripts as read-only supporting material: do not edit, move, stage or commit them. Do not directly import scripts from this folder into the application. When needed, inspect or execute **copies in an isolated experiment area** without modifying the originals and document their source. Record source filename and section/page in documentation where useful. The portable scope summary is in [course alignment](VISION_SCOPE.md#course-reference-alignment).

The instructor's Scenario 2 (THYAO weekday patterns) and Scenario 3 (ASELS technical reversals) scripts are useful reference implementations, not verified production contracts. Check historical availability, adjusted prices, signal/outcome separation, missingness and statistical assumptions before adapting reusable logic. Do not select a dependency merely because a slide installs it.

---

## 4. Collaboration Model

HARNS is developed collaboratively by two contributors. Both must be able to reproduce the same committed code, read approved shared research artifacts, and test the same model version. Collaboration does **not** require two independently deployed microservices or unrestricted production credentials.

Likely focuses, not permanent silos:

```text
Contributor A
  architecture and integration
  harness and controlled AI integration
  documentation and end-to-end review

Contributor B
  data acquisition and quality
  scenario research and backtesting
  model-training experiments and evaluation (shared)
```

Assignments can change. Important modules must be reviewed by both contributors; the model-training task and its data/test protocol must be understandable by both.

**Shared development environment:**

- Use Git branches and pull requests for source code, migrations and documentation.
- The selected storage direction is shared PostgreSQL plus **private** artifact storage for immutable captures and Parquet. Supabase is a preferred managed option, conditional on free-tier, permissions and backup feasibility; the domain must not depend on Supabase APIs.
- Use one authenticated **remote inference endpoint** for the pinned course fine-tuned model when available. Each contributor runs the HARNS application locally and calls the same model version; local inference remains a fallback. Remote hosting is a deployment choice, not a requirement to change the financial core.
- Share immutable snapshot IDs and run metadata rather than absolute paths on one contributor's PC. Do not share a single unrestricted database login or edit published artifacts in place.
- Keep isolated local/test PostgreSQL environments for migrations and fast tests. Never use the shared development database as the target of destructive automated tests.

A central browser-accessible HARNS backend is not required for initial collaboration. If introduced later, it must mediate auth and approved application operations.

---

## 5. Git Workflow

Use feature branches and review changes before merging to `main`.

Recommended pattern:

```text
main
  |
  +-- feature/...
  +-- fix/...
  +-- docs/...
  +-- refactor/...
  +-- experiment/...
```

Examples:

```text
docs/course-llm-and-remote-storage
feature/price-provider
feature/scenario-sector-catchup
feature/remote-llm-adapter
fix/timezone-normalization
refactor/evidence-contract
```

Keep model artifacts, large datasets, local configuration and credentials out of Git. Record model/dataset artifact **identifiers** and reproducibility metadata in reviewed documentation or experiment manifests. Do not commit directly to `main` for feature work.

---

## 6. Pull Requests

Significant changes should be merged through a pull request (PR). A PR should explain:

- what changed and why,
- the course/user requirement or issue it addresses,
- affected modules and contracts,
- tests executed and their results,
- documentation or migration updates,
- known limitations and rollback/recovery considerations when applicable.

Cross-boundary changes (schema, storage, model gateway, shared provider contract) require review by the other contributor. Where relevant, link to the accepted/superseding ADR or tracked open question. For remote storage changes, verify the migration against a non-production PostgreSQL database before applying it to shared development.

---

## 7. Commit Style

Commits should be small and meaningful.

Examples:

```text
docs(architecture): define provider boundary
feat(data): add canonical price bar normalization
test(backtest): add look-ahead regression case
fix(time): preserve market timezone during ingest
refactor(evidence): separate observed and committed evidence
```

Avoid:

```text
update
stuff
final
changes2
working
```

---

## 8. Architecture Decision Records

Significant architectural decisions and their rationale belong in:

```text
docs/adr/
```

Follow the authoritative [ADR process](adr/README.md) for status and review. An ADR records *why* a decision was taken; current interfaces and schema remain owned by the corresponding documents. Do not create ADRs for trivial changes.

Actual existing examples include:

```text
0001-python-modular-monolith-with-inward-dependencies.md
0002-provider-independent-canonical-data-contracts.md
0003-local-storage-and-immutable-dataset-publication.md
0005-harns-owned-harness-and-controlled-ai-boundary.md
```

[ADR 0003](adr/0003-local-storage-and-immutable-dataset-publication.md) already records the accepted **shared PostgreSQL + private artifact storage + Parquet** direction and explains its pre-implementation revision from SQLite. Preserve that decision and its filename; no additional storage ADR is required for this reconciliation.

---

## 9. Open Questions

Truly unresolved decisions belong in:

```text
docs/OPEN_QUESTIONS.md
```

Do not silently resolve open questions inside code. Use short, actionable questions with owner, evidence needed and a decision deadline; avoid leaving already agreed direction as perpetually unresolved.

Examples that still need feasibility or policy checks:

- free-tier capacity, authentication and backup/restore for shared PostgreSQL and private artifacts,
- actual remote GPU inference availability/cost and model serving format,
- final course model after baseline tests (Qwen3-4B candidate; BIST-Financial-Qwen-7B alternative),
- dataset provenance/license and independent test-set suitability,
- instructor clarification about permitted AI-assisted code generation, if not covered by course policy,
- specific future UI, automated channel monitoring, and multi-user deployment.

When resolved, update the authoritative planning document, create/supersede an ADR only if warranted, then implement. Avoid prolonged architecture debate when a small reversible experiment can provide the missing evidence.

---

## 10. Definition of Done

A change is not done only because it runs.

A typical implementation change should satisfy:

- code works for intended input,
- relevant tests pass,
- error cases are handled,
- type/contract expectations are respected,
- no secrets are committed,
- documentation is updated when behavior changed,
- architecture boundaries remain valid,
- no hidden provider or BIST-specific dependency leaked into the core,
- financial assumptions are explicit,
- shared PostgreSQL migrations and artifact references are safe when touched,
- model versions, data rights and held-out evaluation are documented when model work is involved,
- artifacts and tests are reproducible without leaking secrets.

---

## 11. Code Review Questions

Reviewers should ask:

### Correctness

- Does the code do what the requirement says?
- Is the financial logic correct?
- Are edge cases handled?

### Time Correctness

- Does it use only information available at the relevant `as_of` time?
- Could this introduce look-ahead bias?

### Architecture

- Is the logic in the correct module?
- Is coupling increasing unnecessarily?
- Is provider-specific behavior leaking inward?

### Reusability

- Is this generic across compatible instruments?
- Is stock-specific code being duplicated?

### Evidence

- Can outputs be traced to source inputs?
- Are warnings preserved?

### Testing

- Is the important behavior covered?
- Does the test prove the right thing?
- Can this be tested without a live data feed, shared production database or remote GPU?

### Shared Infrastructure and Model Evaluation

- Are PostgreSQL migrations reversible or documented, and do concurrent writes remain safe?
- Is the snapshot manifest published only after its private artifacts are finalized?
- Does the model call use a pinned, authorized endpoint/version and fail visibly rather than silently switching models?
- Are training/validation/test sets separated by source document and, where relevant, time?

---

## 12. DRY and Abstraction

HARNS should follow DRY, but not at the cost of premature generic frameworks.

Good reuse:

```text
calculate_rsi(price_series)
run_scenario(instrument_id, scenario_id)
normalize_price_bars(provider_result)
```

Bad duplication:

```text
calculate_asels_rsi()
calculate_thyao_rsi()
calculate_tuprs_rsi()
```

Bad premature abstraction:

```text
GenericUniversalEverythingProviderPluginFactory
```

Abstract only around real boundaries.

---

## 13. SOLID Usage

SOLID principles should guide design where useful.

Examples:

### Single Responsibility

Use the [canonical terminology](DOMAIN_MODEL.md#canonical-terminology) and [module ownership](ARCHITECTURE.md#5-recommended-module-boundaries), rather than introducing competing definitions here.

### Open/Closed

New providers or scenarios should be addable without rewriting unrelated modules.

### Liskov Substitution

Provider implementations should respect their contracts.

### Interface Segregation

Do not force a crypto provider to implement company fundamentals.

### Dependency Inversion

Core/application logic should depend on abstractions, not vendor SDKs.

---

## 14. Error Handling

Do not hide important failures.

Prefer structured failure categories.

Examples:

```text
DataUnavailable
ProviderFailure
InvalidSchema
UnsupportedCapability
InsufficientHistory
QualityGateFailure
BacktestInvalid
EvidenceInsufficient
```

Do not convert every failure into:

```text
Exception("Something went wrong")
```

---

## 15. Logging

Application logs should be useful for debugging without leaking secrets.

Log categories may include:

- run start/end,
- state transitions,
- provider calls,
- provider failures,
- dataset versions,
- tool execution,
- gate results,
- model calls (model ID/version, latency, status and safe usage metadata),
- database migration and artifact-publication failures,
- retries.

Do not log:

- API keys,
- passwords,
- broker credentials,
- sensitive tokens,
- raw restricted transcripts or proprietary training samples,
- full prompts when their source content is not approved for storage.

Do not send private document contents or credentials to third-party logging/telemetry without a rights and security review.

---

## 16. Testing Strategy

Testing should be layered.

### Unit Tests

For:

- indicators,
- metrics,
- transformations,
- scenario rules,
- time filtering,
- evidence builders.

### Contract Tests

For:

- provider interfaces,
- repositories,
- serialization,
- canonical schemas,
- LLM adapters' structured-output and error contracts,
- private artifact-store reference/authorization behavior.

### Integration Tests

For:

- provider -> normalize -> store,
- scenario -> backtest -> evidence,
- harness state transitions,
- replay,
- PostgreSQL migration and database transactions on an isolated test database,
- upload/finalize/manifest publication using an isolated artifact-store fixture,
- remote model gateway behavior using a local mock endpoint.

### Regression Tests

For:

- previously fixed financial bugs,
- look-ahead issues,
- changed strategy behavior,
- provider schema changes,
- model/prompt/schema revision compatibility,
- simultaneous publication attempts and retry idempotency.

### Model Development Evaluation

The course fine-tuned model needs a separate reproducible evaluation process, **not** merely ordinary application unit tests:

- preserve pinned base model and trained checkpoint/adapter references;
- record dataset sources, permitted uses, labeling policy and split manifests;
- prevent near-duplicate reports, disclosures and source documents from appearing in both training and held-out test sets;
- compare base and fine-tuned model on the same held-out examples;
- measure source-grounded correctness, unsupported claims, refusal/uncertainty and structured-output validity;
- separately run the course A–E harness experiments using a fixed model/configuration per comparison.

Training protocol and acceptance criteria are owned by [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md); [AI_AND_HARNESS](AI_AND_HARNESS.md#28-course-harness-experiments) owns runtime harness experiment semantics. Never report a model as improved without measured evidence.

---

## 17. Financial-Specific Tests

HARNS should explicitly test for:

- no future data leakage,
- correct transaction-cost handling,
- correct benchmark alignment,
- correct timezone handling,
- correct universe version,
- correct missing-data behavior,
- sufficient sample-size enforcement,
- stored view replay versus deterministic recomputation guarantees,
- post-generation evidence/value/unit/period verification,
- snapshot publication interruption/retry behavior across **PostgreSQL and private object storage** (no distributed transaction assumption),
- concurrent run/publication idempotency and immutable object keys,
- independent lifecycle, research assessment and human review,
- confirmation-time events, overlapping outcomes and OOS boundary leakage.

---

## 18. Test Data

Prefer small deterministic fixtures for unit tests.

Do not make every test depend on live internet access.

Provider integration tests may use controlled snapshots. Model adapters should use mock outputs for routine tests; training runs and live endpoint tests belong in separately marked experiments.

Do not make fast CI tests depend on shared Supabase resources, credentials, a GPU service or external model uptime. Use isolated PostgreSQL/test storage and pinned test fixtures.

This reduces flaky tests and improves reproducibility.

---

## 19. Live Provider Tests

External provider tests should be separated from normal fast tests because providers may:

- be unavailable,
- rate-limit,
- change schema,
- require credentials,
- return different latest data.

The same rule applies to live remote inference, KAP/Fintables access, official macro APIs and object-storage availability. Use explicit integration-test markers/configuration and redact captured responses when retention is restricted.

A provider failure should not automatically make unrelated analytics tests fail.

---

## 20. Formatting, Linting, and Typing

The repository should enforce consistent formatting, linting, appropriate static typing and tests. A lightweight proposed Python baseline is:

- `pytest` for unit, contract, integration and regression tests;
- `ruff` for linting and formatting;
- type hints with `mypy` where practical, introduced incrementally;
- a documented lockfile-based dependency workflow (for example `uv`) selected during repository setup;
- a CI job running fast, offline tests and static checks without requiring production credentials.

These are implementation-tool recommendations, **not existing configured tools**. Pin exact versions after the first working environment is created; do not assert that CI, test coverage or tooling already exists.

---

## 21. Python Environment

Use a reproducible Python environment on both contributors' machines and CI. Prefer a committed Python-version declaration, dependency manifest and lockfile; each contributor uses a local virtual environment rather than sharing environment directories.

Keep application, notebook/research, and model-training dependencies organized so GPU tooling does not become a mandatory installation for the HARNS web/CLI runtime. If training requires a remote GPU runtime, record Python/CUDA/library versions and package constraints with the experiment.

Document first-time setup, tests, model endpoint configuration and isolated PostgreSQL migration commands once selected. Do not manually install undocumented dependencies into the repository workflow.

---

## 22. Configuration

Externalize deployment/runtime settings; do not encode environment-specific values in financial domain logic.

Examples:

- PostgreSQL connection URL and safe connection limits,
- private object-storage endpoint/bucket/prefix and access credentials,
- provider API credentials and access policies,
- remote LLM endpoint, model/adapter identifier and generation configuration,
- locally selected development/test model fallback (explicit, never silent during evaluated runs),
- snapshot/artifact cache locations, timezone/market policies and research defaults,
- logging level and feature flags for opt-in experiments.

Store secrets outside version control through environment variables or deployment secret management; provide a redacted `.env.example` without functional passwords. Each contributor receives the **least privileged** credentials required. Do not place unrestricted database or model service keys in a frontend or external AI prompt.

Normal finance runs should record the selected model and research configuration so a later deployment/configuration change does not rewrite the meaning of historical results.

---

## 23. Data in Git

Do not commit large generated datasets or model artifacts.

Git **should contain**:

- source code, reviewed migrations, documentation and schemas;
- small legal deterministic fixtures and sanitized representative records;
- pinned requirements/lockfiles, training configuration and reproducibility manifests without restricted content;
- code/tests for adapters and approved scenario/backtest logic.

Git **should not contain**:

- large OHLCV histories, generated Parquet, raw/private source captures or licensed full transcripts;
- local database files, PostgreSQL dumps, private object-storage exports or access tokens;
- model weights/checkpoints, LoRA adapters, model caches or large training/evaluation datasets;
- environment secrets, private credentials or temporary experiment files.

Use versioned private artifact storage for permitted shared datasets, model artifacts and large research results. Git references the immutable artifact IDs/hashes and documented reproduction process, not developer-specific local file paths. Keep `/local_reference/` ignored.

---

## 24. Notebook Policy

Notebooks are useful for exploration, teaching, reference-script reproduction, training pilots, and the course demonstration.

Important reusable analytics and training/evaluation logic should live in tested Python modules or versioned scripts, not only in cells. A notebook should call project code wherever possible and document input snapshot, model/dataset version and environment.

Do not commit embedded access tokens, huge cell outputs, private transcripts or model checkpoints. Use notebooks as reproducible entry points, not the only implementation.

---

## 25. Experimental Code

Experiments must not silently become production logic or overwrite official research records. An experiment should record:

- question/hypothesis and task type;
- dataset/snapshot and time visibility policy;
- parameters, tool/code/model versions and random seed where applicable;
- results, comparison baseline and uncertainty/limitations;
- provenance and permission to use any third-party data or code.

Model fine-tuning experiments should additionally track training/validation/test dataset manifests, base model revision, LoRA/QLoRA settings, checkpoint artifacts, and held-out scores. Preserve failed runs as evidence of what was tried rather than choosing only successful attempts.

If an experiment becomes part of HARNS, promote its reusable implementation through normal module review, contract tests and versioning. Do not promote a research strategy only because parameter search gave a favorable in-sample result.

---

## 26. AI-Assisted Development

AI coding assistants (such as Codex or Claude) may be useful for implementation, tests, refactoring, documentation and research, **subject to the course's actual AI-use rules**. The local Week 1 AI-use slide permits assistance and requires disclosure of materially used prompts/outputs. The original October 27 announcement is unavailable in the reviewed references, so any later restrictions or changes to that policy remain unverified. Do not assert either an institutional ban or unrestricted permission. Confirm the boundary in [C19](OPEN_QUESTIONS.md#course-mvp) and disclose material assistance under the applicable policy.

Distinguish three roles:

1. **Developer assistance:** tools that suggest/write code, reviewed and understood by the contributors.
2. **Course model:** a documented, group-developed and evaluated open-weight financial LLM; an unmodified GPT/Claude API is not a substitute.
3. **Future optional runtime models:** external commercial-model adapters for the personal HARNS roadmap, outside the primary course deliverable.

Contributors remain responsible for financial semantics, code correctness, model data rights, security and final review. AI-generated changes must be tested and explained rather than merged because they appear plausible. Never send private API keys, unpublished licensed datasets or restricted documents to an external coding model without authorization.

---

## 27. Prompt / AI Output Documentation

The course materials require documentation of material AI assistance. Keep prompts and generated work used in deliverables where allowed, recording tool identity and what contributors actually verified; follow Week 1's course-specific instructions rather than inventing a universal logging rule.

Separately, HARNS runtime must preserve the original approved model inputs/outputs, prompt/model versions and verification outcomes under [replay policy](AI_AND_HARNESS.md#18-decision-log-and-replay). Fine-tuning datasets, hyperparameters and held-out evaluations belong in [MODEL_TRAINING_AND_EVALUATION](MODEL_TRAINING_AND_EVALUATION.md) and experiment manifests.

Do not copy secrets, restricted source content, or private training examples into appendices, Git history or external logging services. This policy does not require archiving every casual development chat.

---

## 28. Dependency Discipline

Prefer mature, maintained dependencies over rewriting difficult financial/ML infrastructure, but check task fit and licensing first. Before adding a dependency, ask:

- Does it solve a current, named requirement with verified APIs and supported versions?
- Is the capability hard to implement or test correctly ourselves?
- Do source license, data license and redistribution conditions permit the intended use?
- Can the library remain behind a provider/analytics/backtest/model adapter?
- Does it create vendor lock-in, hidden data fetches or extra operational cost?
- Can its behavior be validated with small deterministic fixtures?

Current direction: pandas/NumPy and provider-specific adapters for canonical data; conditional [vectorbt evaluation](RESEARCH_AND_BACKTESTING.md#backtest-implementation) for position-based backtests; and the proposed [model-training stack](MODEL_TRAINING_AND_EVALUATION.md#8-pilot-training-procedure). Source-access and instructor-substitution questions belong to [data policy](DATA_AND_PROVENANCE.md#4-initial-data-sources) and [C4](OPEN_QUESTIONS.md#course-mvp), not an assumed paid dependency.

[daily_stock_analysis](https://github.com/ZhuLinsen/daily_stock_analysis) is a particularly relevant reference for provider fallback, model interfaces, report history and later research-outcome evaluation. Also evaluate bounded components and tests from [FinRobot](https://github.com/AI4Finance-Foundation/FinRobot), [FinGPT](https://github.com/AI4Finance-Foundation/FinGPT), [TradingAgents](https://github.com/TauricResearch/TradingAgents), [vectorbt](https://github.com/polakowo/vectorbt) and related projects where they solve a current requirement. OpenBB remains an adapter-design reference, not a mandatory framework. Record the exact source revision, license/data rights, adaptations and validation before reuse; none of these references implies completed integration or proven financial correctness.

Use third-party code only with suitable license compliance and attribution. **Do not copy entire repos into HARNS** simply to reuse one calculation or workflow.

---

## 29. Framework Policy

Framework choices should follow actual module requirements.

- PostgreSQL is the chosen collaborative metadata database. Schema migrations are **required** and version-controlled; the exact migration library is selected during implementation, not deferred as a future capability.
- Private object storage and remote inference are selected infrastructure directions. Supabase is the preferred managed deployment option subject to feasibility; the application must remain provider-independent.
- `vectorbt` remains conditional on licensing, compatibility and the validation in [backtest implementation](RESEARCH_AND_BACKTESTING.md#backtest-implementation). Pure deterministic event studies can be implemented with pandas; both need independent verification and point-in-time controls.
- For the course LLM, prefer an open-weight model with recorded supervised fine-tuning and offline evaluation. Model-training libraries are separate from runtime analysis dependencies.
- LangGraph, CrewAI, AutoGen, Google ADK, complex scheduling/message-bus infrastructure and a full production UI remain deferred unless concrete requirements justify them.

Deferred does not mean rejected. Do not add a framework merely to claim a larger tech stack.

---

## 30. Backward Compatibility

Before the first stable course milestone, internal APIs may evolve.

After important artifacts or runs depend on a schema:

- version breaking formats,
- migrate intentionally,
- keep historical artifacts interpretable.

Do not silently reuse the same schema version for incompatible structures.

---

## 31. Security Review

Before merging code touching credentials, external URLs, file downloads, remote PostgreSQL or private storage, model execution, AI tool calls, user-provided documents or future broker integration, perform an explicit security review.

Checks include least-privilege database roles, transport encryption, private object access, credential rotation/revocation, prompt-injection boundaries, file/URL handling, safe logging and unauthorized cross-user/run access. Frontend clients and AI agents must not receive unrestricted service credentials; model endpoints must authenticate callers and enforce resource limits.

No real broker execution belongs in the course implementation. Do not expose destructive admin/database operations through MCP. Maintain a documented recovery/backup procedure for shared artifacts and test it on non-production data.

---

## 32. Documentation Update Rules

Update documentation when architecture, storage, model-development scope, a provider contract, scenario, workflow/gate or course requirements change. Do not duplicate detailed schemas across docs; update the authoritative owner and link from dependent documents.

For cross-cutting changes, explicitly check the relationships among:

- `ARCHITECTURE.md` — ownership and dependencies;
- `DATA_AND_PROVENANCE.md` — shared PostgreSQL, artifact publication and data rights;
- `AI_AND_HARNESS.md` — LLM endpoint, evidence, gates and replay;
- `DOMAIN_MODEL.md` — canonical entities and status terms;
- `ROADMAP.md` and `OPEN_QUESTIONS.md` — implementation order and unresolved feasibility;
- `MODEL_TRAINING_AND_EVALUATION.md` — training and held-out evaluation.

Existing accepted ADRs remain historical explanations. When a previous major decision is replaced, record the change using the ADR process without silently rewriting the old rationale. Do not claim all documents are consistent until a cross-document review has been completed.

---

## 33. Suggested Issue Structure

A useful issue should include:

```text
Problem
Why it matters
Scope
Acceptance criteria
Dependencies
Out of scope
```

Research issues should also include:

```text
Hypothesis
Dataset
Evaluation method
Risks / bias concerns
```

---

## 34. Suggested Milestone Discipline

[ROADMAP](ROADMAP.md) is the single owner of milestone names, dependency order and acceptance criteria. Implement each milestone as small reviewed parts. Do not turn the future capability backlog into current tickets without a concrete requirement.

---

## 35. Senior-Level Quality Standard

"Senior-level" does not mean using the largest number of technologies.

It means:

- explicit boundaries,
- justified trade-offs,
- controlled change,
- reproducibility,
- strong testing,
- clear failure handling,
- good observability,
- understandable code,
- durable documentation.

Complexity should be earned by requirements.

---

## 36. Current Rule

During implementation:

> **Do not let implementation convenience silently redefine the architecture.**

Prioritize a small working course research slice, a separately testable group-developed LLM, and reproducible experiments. Resolve unavoidable feasibility questions using controlled tests, not speculative framework changes. Preserve the ability to replace remote services without rewriting the financial domain.
