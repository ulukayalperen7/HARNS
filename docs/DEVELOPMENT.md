# HARNS — Development

## Course question reference verification — 2026-11-19

The five question contracts pin calculation meanings separately from evidence completeness.
Catch-up exposes target-excluded peers and the inclusive selected group as explicit
references; current source5/calculation3 uses canonical reference_return. Default numeric
peer rules and Strategy B stay unchanged. All selection, forward and cumulative closure
windows share the chosen reference.

Missing reference/field and CLI/source5 cases were observed RED then GREEN. Seven additional
cases cover inclusive median arithmetic, strength gates, future/missing guards, invalid
choice, CLI persistence/retry and source5 rendering. Working and clean-archive PostgreSQL
suites pass1527 tests; Ruff and strict mypy pass218 files. Independent review executed46
focused tests with no actionable findings. The isolated wheel matches123 source modules
and the packaged dictionary. Four real strict/descriptive retail/reference runs and four
new package exports reproduce from both working and installed code. Original contract3
and4 package exports retain exact source/view bytes. Descriptive MAVI gaps differ between
reference populations as expected; no candidate/source eligibility is upgraded.

Official TUPRS financial-statement inventory captures11 candidate period documents from
2023 year-end through2026 half-year with hashes and extracted page locators in the private
store. Period coverage is not verified publication/revision history or metric extraction.
KAP availability matching and accounting/EBITDA denominator reconciliation remain required.

## Reproduced strategy stability verification — 2026-11-19

The stability slice adds32 pure/application/PostgreSQL CLI checks. Missing analytics,
application and CLI entry were observed RED before implementation. Tests cover hand-computed
Bartlett covariance, negative serial covariance, short/constant inputs, explicit bounds,
paired arithmetic differences, past-only conditions, warmup, forged values/identities,
source-mode/size boundaries, A–D source reproduction, blocked results and immutable retries.
Working and clean-archive PostgreSQL suites pass1520 tests; Ruff lint/format and uncached
strict mypy pass218 files. Fresh independent review executed32 focused checks and found
no actionable findings. An offline isolated wheel matches all123 source modules and the
packaged dictionary byte-for-byte.

Actual fixed-cohort studies retain every lag1/5/20 sensitivity, plus A–D strict/descriptive
pilots:98 diagnostic runs reproduce unchanged. Nine stocks have complete full-period
strategy paths and30 have complete OOS paths. Strict sources and actual C/D strategy
results remain blocked. Same-stock benchmark conditions are descriptive and past-only;
nominal mean intervals do not verify stationarity, selection validity or a market regime.
Private source values/reports stay outside Git. Harness integration and LLM work remain
separately scheduled.

## Explicit event rates and combined cohorts — 2026-11-19

Catch-up summaries distinguish positive relative returns from full gap closure; weekday
summaries distinguish positive endpoints from the complete two-day rising pattern.
Failure proportions use completed selected signals, not a population false-positive rate.
Lower-Bollinger comparisons include confirmed RSI-trough/high-volume and bearish
Supertrend/below-cloud cohorts with causal confirmation and explicit unknown counts.

Missing fields were observed RED, then focused counterexample, censoring and parity cases
passed. Working and clean-archive PostgreSQL suites pass1488 tests, Ruff lint/format and
strict mypy214. Fresh independent review passed83 focused cases with no actionable findings.
The isolated installed wheel matches all121 Python modules and the packaged dictionary
byte-for-byte. Current strict/descriptive question packages reproduce with552 catalogue
rows and ASELS as the technical target; retained source-version packages reproduce unchanged.
All30 fixed-cohort source/study executions are recorded in the private artifact store;
[readiness](COURSE_DATA_READINESS.md) preserves21 missing historical observations and
strict source/identity/comparability limitations. No eligibility or completion flag is upgraded.

## Stored report package verification — 2026-11-19

[Report packages](REPORT_PACKAGE.md) add14 focused cases and one real PostgreSQL/CLI
publication/export test. Full working/clean-archive PostgreSQL suites passed1486 tests;
Ruff lint/format and uncached strict mypy passed across214 files. A fresh whole-branch
review found no material issue; additional corruption/identity/symlink branch assertions
remain optional test coverage beyond the executed cases.

The isolated offline wheel matches121 Python modules and the packaged dictionary bytes.
Installed-runtime proofs export strict/descriptive packages with4 scenario and4 performance
views,21 files each. Original JSON bytes, repeated export, retained run retry and reopened
stored-view replay match. The packages disclose6 declared cohort targets versus9 cohort
inputs and preserve missing coverage and false eligibility/course-completion flags.
Source calculations are preserved, not recomputed by this export. Private reports and
financial values remain outside Git.

## Reproduced strategy metrics verification — 2026-11-19

[Strategy metrics](STRATEGY_METRICS.md) add25 focused arithmetic/source-reproduction
cases and one real PostgreSQL/CLI retry case. Full working and clean-archive PostgreSQL
suites passed1471 tests; Ruff lint/format and uncached strict mypy passed across211 files.
A fresh whole-branch review found no material issue.

An offline isolated wheel installation matches119 packaged Python modules. It reproduced
nine retained metric runs: A/B/C/D in strict/descriptive modes and an explicitly labeled
zero-reference A sensitivity. Original source reports are preserved; retry and reopened
stored-view replay match. Actual C/D strategy metrics remain null because their source
gates are blocked, while separately verified buy-and-hold ledgers stay inspectable.
No risk-free reference is inferred, source eligibility upgraded or private result committed.

## Technical catalogue verification — 2026-11-19

The [causal technical study](TECHNICAL_EVENTS.md) adds35 focused checks and one real
PostgreSQL/CLI persistence/retry/reopened-replay test. The full suite passed1445 tests
in working and clean archived source. Ruff lint/format and uncached strict mypy passed
across206 files. A fresh whole-branch review reported no actionable issue.

The isolated offline wheel installation matches116 packaged Python modules exactly.
It reproduces a retained EREGL study over the2024–2026 window:22 families,528 partition/
cohort/horizon summaries and1008 event records. Retry and reopened stored-view replay
match. These counts are descriptive implementation evidence, not profitable signals or
source certification. Strict mode retains a data-quality block; no private financial
values or generated study artifacts enter Git. Statistical bounds are nominal references;
dependence-aware inference, regimes and course-wide reports remain required work.

## Controlled tool execution verification — 2026-11-19

The [in-process controller and context admission audit](WORKFLOW_CONTROL.md) add27 tests
for order/parameter bypasses, receipt reuse, gate stops, failure/cancellation, reentry,
artifact integrity, exact read-only reproduction and sanitized CLI output. The full
PostgreSQL suite passed1409 tests in both the working tree and a clean staged archive.
Ruff lint/format and uncached strict mypy passed across202 files.

A pinned-uv wheel/sdist build and offline isolated runtime installation succeeded;
114 packaged/installed Python modules match the archived source bytes. The installed
runtime reproduced both genuine strict and observed Fed news/caption selection audits:
source consistency passes, admission remains BLOCKED, original source bytes are preserved
and read-only replay returns identical transcript refs. No model, provider fetch or
database call is needed for that audit. No source approval, committed evidence or E
performance result is asserted. A fresh whole-branch review found no actionable issue.

**Status:** Phases 1–3 implemented and reviewed; registry and acquisition results remain in memory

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

Phases 1–3 implement the Python foundation, canonical instrument registry, versioned universe operations and daily price acquisition. Persistence, financial analytics and the LLM training/runtime pipeline remain future work. Accepted ADRs and conceptual module boundaries are unchanged.

### Local Development Commands

Use **CPython 3.13.18** (declared in `.python-version`) and **uv 0.13.8**. Python 3.13 is the initial supported runtime line; reassess the Python constraint when adding actual analytics dependencies. Efe's offline training environment is independent and may use its own compatible Python/GPU stack.

From the repository root, on Windows PowerShell or a POSIX shell:

```shell
python -m pip install uv==0.13.8
uv sync --locked
uv run --locked harns smoke
uv run --locked python -m harns smoke
uv run --locked harns reference-demo
uv run --locked harns --help
uv run --locked harns --version
```

If Python is not available for bootstrapping, use the [official uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/) to install the same uv version. `uv sync --locked` downloads the declared Python if necessary and creates a local `.venv`; activation is unnecessary. Initial setup needs internet access for Python/tools. The application and normal tests make no external-service calls and require no credentials.

The runtime includes yfinance and tzdata for daily acquisition. `uv_build` is the pinned packaging backend. pytest, Ruff and mypy are development-only dependencies; `uv.lock` pins their resolved versions and transitive dependencies. The [uv project workflow](https://docs.astral.sh/uv/guides/projects/) and [build backend](https://docs.astral.sh/uv/concepts/build-backend/) support this small pure-Python package without an additional build framework.

```text
src/harns/
  __init__.py
  __main__.py
  config.py
  logging.py
  domain/
    reference.py
    instruments.py
    universes.py
  application/
    reference_demo.py
  interfaces/
    __init__.py
    cli.py
tests/
  test_config.py
  test_logging.py
  test_cli.py
  test_instruments.py
  test_universes.py
  reference_fixtures.py
.github/workflows/ci.yml
pyproject.toml
uv.lock
.python-version
.env.example
```

Run the same checks used by CI:

```shell
uv run --locked pytest -q
uv run --locked ruff check src tests
uv run --locked ruff format --check src tests
uv run --locked mypy
uv build
```

`uv run --locked ruff format src tests` applies formatting. Tests use pytest's importlib mode and exercise the installed package, including subprocess checks from a temporary directory. mypy uses strict checking for source and tests. The CI workflow runs these checks on Windows and Linux, then smoke-tests the built wheel in an isolated runtime environment. GitHub Actions status is separate from local verification.

`uv build` creates an sdist and a wheel under ignored `dist/`, building the wheel from the sdist. The package includes only the application; the sdist additionally includes tests, the lockfile and Python declaration. Local references, credentials, datasets and generated artifacts are not distribution inputs. Install a wheel into a separate environment with `uv pip install --python <environment-python> <wheel-path>`, then run its `harns smoke` entry point. For a runtime-only checkout installation, use `uv sync --locked --no-dev`.

When changing dependencies intentionally, use `uv add <package>` (or `uv add --dev <tool>`), review both `pyproject.toml` and `uv.lock`, and rerun checks. Use `uv lock --upgrade-package <name>` for a targeted update. Update `.python-version` deliberately for Python patches; keep the pinned uv version aligned in `pyproject.toml`, CI and these instructions. Ordinary setup must use `--locked` so stale manifests fail instead of silently changing the resolved environment.

### Foundation Configuration and Failure Behavior

Only `HARNS_LOG_LEVEL` is implemented: `DEBUG`, `INFO` (default), `WARNING`, `ERROR`, or `CRITICAL`, case-insensitive with surrounding whitespace ignored. Empty or unsupported values are configuration errors. No future database/provider/model settings are invented in this phase.

PowerShell: `$env:HARNS_LOG_LEVEL = 'DEBUG'`; POSIX: `export HARNS_LOG_LEVEL=DEBUG`. Alternatively, copy `.env.example` to ignored `.env` and run `uv run --locked --env-file .env harns smoke`. HARNS itself does **not** load `.env` implicitly. Process environment variables take precedence over uv's env file. Never commit a populated `.env`.

`harns smoke` validates settings and logging startup, writes a JSON result to stdout and JSON log lines to stderr, and returns 0. It does not establish database, provider or model readiness. Invalid configuration returns 2 with a safe error message and no success output; argparse usage errors also return 2. Help/version work without valid runtime settings. Unexpected programming failures propagate for diagnosis rather than becoming successful results or silent fallbacks.

Logs contain a UTC timestamp, level, logger and message. Configuration owns only the `harns` logger namespace and can be repeated without duplicate handlers; root logging is untouched. Exception logging includes the exception class, excluding exception text, traceback and arbitrary extra fields by default. This is **not automatic redaction of message text**: callers must use safe event messages and never interpolate secrets or raw restricted content. Operational logs are not immutable research/audit records; those remain future work.

### Phase 1 Verification Record — 2026-11-16

On Windows with CPython 3.13.18: 28 tests passed; Ruff lint/format and strict mypy checks passed. A fresh environment created from the source distribution passed the same tests and checks. The built wheel ran both entry points from outside the repository in a separate environment containing only HARNS, with no runtime dependencies. Distribution contents and Git ignore rules were checked for local references, secrets and generated artifacts. Linux execution is covered by the configured CI job, not by this local verification record.

Development assistance: OpenAI Codex prepared the Phase 1 implementation, tests and setup documentation under the user's explicit Phase 1 request, and executed the verification above. This records the material assistance; course disclosure requirements and contributor review remain as described in sections 26–27.

### Phase 2 Verification Record — 2026-11-17

The completed registry/universe implementation and Phase 1 regressions pass 89 tests on Windows with CPython 3.13.18. Ruff lint/format and strict mypy pass. Tests cover duplicate/conflicting registration, issuer separation, dated provider aliases, renames/reuse, system protection, custom lists, effective boundaries, public/possession visibility, corrections, stale edits, idempotency, malformed inputs and immutable research selections. The built source distribution passed the same checks in a fresh environment; the wheel ran the startup smoke check and reference demo from outside the repository in an environment containing only HARNS. Package contents and Git exclusions were checked. OpenAI Codex provided implementation and test assistance under the user's Phase 2 request.

Run `uv run --locked harns reference-demo` for the executable synthetic example. Expected output reports identity reuse, two historical/frozen members, one current member and a blocked direct system edit. No real constituents or provider capabilities are asserted. CI executes both the foundation smoke check and this demo against the checkout and isolated wheel on Windows/Linux.

Future adapters should use `InstrumentRegistry.register`/`replace_aliases` and `UniverseCatalog.set_custom_members`/`synchronize` rather than manipulating stored records. See [identity operations](DATA_AND_PROVENANCE.md#implemented-identity-operations) and [universe operations](DATA_AND_PROVENANCE.md#implemented-universe-operations) for required keys, revision expectations and time semantics. There is no persistent CLI database: each demo invocation starts fresh. Authentication, real synchronization and durable snapshots are intentionally absent.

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
| [DETERMINISTIC_RESEARCH](DETERMINISTIC_RESEARCH.md) | Executable local snapshot/catch-up/replay commands, adapter operations and current slice limitations |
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

The configured Phase 1 Python baseline is:

- `pytest` for foundation tests, with future contract/integration/regression tests added alongside their modules;
- `ruff` for linting and formatting;
- strict type checking with `mypy` for current source and tests;
- `uv` with a committed `uv.lock` and a pinned Python/tool version;
- a CI job running fast, offline tests and static checks without requiring production credentials.

See [local commands](#local-development-commands) for exact usage. These checks do not establish financial correctness or integration coverage for modules that have not been implemented.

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

### Daily market-data demonstration

```shell
uv run --locked harns prices THYAO.IS --start 2026-11-02 --end 2026-11-07
uv run --locked harns prices XU100.IS --index --start 2026-11-02 --end 2026-11-07
```

These are explicit network smoke tests, separate from default pytest. End is exclusive.
JSON reports identity, selected provider, coverage, fetched time, latest observation,
basis, warnings and attempts. Exit 1 means no accepted response. The disposable registry
uses user-selected aliases, not authoritative instrument-master evidence. No durable
market data is written. A successful fetch does not establish historical research readiness.
Runtime dependencies now include yfinance and tzdata, with transitive dependencies locked.
See DATA_AND_PROVENANCE for acquisition contracts, source checks and limitations.

### Phases 1–3 review and hardening — 2026-11-17

Reviewed configuration/logging, identity and aliases, universe history/frozen selections,
and price acquisition as one modular monolith. Domain remains independent of SDKs and
storage; the acquisition port is small and consumed by application orchestration. Existing
identity conflict, historical visibility, immutable history, idempotency and universe
protection tests remain green. No architecture rewrite or additional provider was warranted.
Acquisition intentionally uses the latest registry revision; it is not a historical replay
API. Replay must use pinned captures and reference revisions, not a fresh acquisition.

Corrected malformed-response handling, typed retry bounds, request identity validation,
index/equity unit compatibility, Istanbul date boundaries, impossible visibility timestamps,
structured rejection diagnostics, and SDK missing-data classification. Transformation and
validation versions advance with the behavior. Cohort audit results and unresolved financial
limitations are recorded in DATA_AND_PROVENANCE. Header/current-status inconsistencies were
corrected; an existing mixed-encoding provenance section was repaired to UTF-8.

Security review: no secrets, private course documents, raw market data or generated files
are included in Git. Network access remains through the installed SDK, with bounded retry
configuration and no caller-supplied endpoints. Error outcomes expose safe categories;
source captures remain separate from CLI/log output. SDK calls can exceed a single HTTP
timeout because one fetch may perform multiple requests. Per-operation hard cancellation,
source retention rights and durable audit publication remain future concerns.

Verification on Windows, CPython 3.13.18: 120 offline tests passed; Ruff lint and format,
strict uncached mypy, locked uv sync, source/wheel builds, and isolated Python 3.13 wheel
startup/reference demos passed. Live cohort/source probes and accepted/rejected CLI checks
were executed separately, including one retried timeout. This does not claim Linux execution,
CI success, tick precision, official historical membership or validated corporate actions.
The built sdist also passed all 120 tests in an isolated environment. Distribution contents were inspected: private references, coverage-audit outputs and secrets paths were absent. No dependency changes or Phase 4 storage implementation were needed.

The initial hardening PR CI passed lint, types, tests and builds on Windows/Linux,
but isolated wheel installation failed because the offline resolver lacked cached
registry metadata for tzdata. CI now exports exact runtime versions from uv.lock
and permits dependency resolution during isolated wheel installation. Both revised
wheel smoke commands passed locally; their remote status is reported separately.

### Local deterministic research verification — 2026-11-18

On Apple M5 / 16 GB with CPython 3.13.18, the snapshot/catch-up/replay slice passes
158 tests including real isolated PostgreSQL 17 checks. Ruff lint/format and strict
uncached mypy pass. Integration tests cover concurrent/idempotent snapshot publication,
immutable rows, completed-run replay across connections and foreign-key rollback.
The CI configuration includes an Ubuntu PostgreSQL service job; remote results must be
checked for the actual branch commit rather than inferred from this local record.

Source and wheel builds include both SQL migrations. A local live demonstration archives
BIMAS/MAVI price captures and the rejected MGROS capture for the supplied historical
period. Both strict and descriptive three-stock requests produce stored ANALYSIS_UNSAFE
reports. An explicitly selected two-stock descriptive request produces 32 events;
same-attempt reruns and stored-view replay return identical reports. These checks verify
the executable path, not official sessions, point-in-time correctness, a complete retail
scenario or a trading strategy. Source data and reports remain ignored local artifacts.

### Scheduled-session verification — 2026-11-18

The source-backed 2024–2026 BIST scheduled calendar passes the full 180-test suite,
including the isolated PostgreSQL tests. Ruff lint/format and strict uncached mypy pass.
Independent review checked all three retained official PDF hashes and the holiday/half-day
transcriptions, and independently ran all 180 tests. A wheel build includes the reference
JSON byte-for-byte and excludes source PDFs/local artifacts. The installed wheel's schedule
command also runs with offline dependency resolution outside the repository.

Against the 673 scheduled dates in the supplied course period, all 31 retained provider
captures have matching date labels. Twenty-two responses contain null OHLC on scheduled
sessions. Fresh BIMAS/MAVI captures pin the calendar and permit only descriptive research;
MGROS stays rejected. The full retail request remains blocked. The explicit two-stock
descriptive run produces 32 events; same-attempt retry and stored replay match exactly.
This verifies scheduled-date handling, not exceptional closures, historical session-end
availability, price adjustment factors or full course readiness.

### Explicit quarantine verification — 2026-11-18

The missing-OHLC derivative preserves the rejected parent and hash-verified raw capture,
records exclusions, validates retained rows and keeps strict eligibility false. Independent
review found no important correctness/provenance issue and ran 193 tests with PostgreSQL 17.
Additional regression checks cover missing expected currency and excluded non-session rows.
The final suite passes all 195 tests with PostgreSQL 17; Ruff lint/format and uncached
strict mypy pass. Source/wheel builds succeed. Wheel inspection verifies both quarantine
modules, two migrations and the exact calendar JSON, with no private/generated artifacts.
The installed wheel's quarantine help runs with offline dependency resolution.

The live BIMAS/MGROS/MAVI demonstration retains the original ANALYSIS_UNSAFE request.
Explicit MGROS quarantine yields 672 usable rows from 673 source rows; its missing
9 April 2024 session stays in the calendar. The derived three-stock descriptive report
contains 41 events and 21 excluded signal dates, with state INVESTIGATE. Strict mode
remains ANALYSIS_UNSAFE. Same-attempt reruns and stored replay match exactly. Source
responses, reports, database and probe scripts remain ignored local artifacts.

Security review: quarantine reads only existing artifact references, verifies their
integrity and publishes through existing repository/storage ports. It accepts no source
URL, performs no network acquisition and does not expose database errors or raw captures
in CLI errors. No new runtime dependency, external provider or shared service is introduced.

### Weekday calculation verification — 2026-11-19

The fixed-pattern Scenario 2 pure core passes 18 targeted tests and the full 213-test
suite with PostgreSQL 17. Hand-calculated cases cover winning/losing outcomes,
unconditional comparisons, separate full-pattern counts, split/holiday/price gaps,
incomplete weeks, future-price invariance, explicit costs and Decimal precision isolation.
Independent review passed all 18 targeted tests and found no important issue. The core
does not own source acquisition, temporal eligibility, stored-run or CLI composition.
Lint/format and uncached strict mypy pass. Source/wheel builds from tracked Git contents
exclude local Finder metadata and private/generated artifacts; the installed calculation
module runs with offline dependency resolution outside the repository.

A private live THYAO capture for 2024-01-01 through 2026-09-10 retains its rejected parent
and explicit missing-OHLC derivative (672 usable bars). The source-backed calendar is
pinned. With split 2026-01-01 and 10 bps per side, 86 IS weeks are eligible and 18 selected;
30 OOS weeks are eligible and 3 selected. Completed selected outcomes number 18 and 3;
full five-day pattern matches number 5 and 0. Combined gross means are approximately
1.3017% IS and 0.1303% OOS, versus unconditional means 0.6852% and 0.6157%. The OOS
cost-sensitivity mean is approximately -0.0698%. There are 25 dated excluded weeks;
the final partial OOS outcome is absent from the unconditional completed denominator
(29). Repeated calculation is identical. Three selected OOS observations cannot establish
stability or profitability. Prices are latest-vintage, strict eligibility remains false,
and captures/manifests/full outputs stay in ignored local storage.

### Stored weekday workflow verification — 2026-11-19

The pinned single-snapshot `weekday` application/CLI path passes the full 233-test suite
with isolated PostgreSQL 17. Tests cover strict/rejected gates, market and bar semantics,
study/calendar bounds, missing prices and quarantine lineage, future-price invariance,
artifact integrity, retry conflicts, secret-safe errors and cross-connection stored replay.
The independent reviewer found no important issue and passed 53 focused calculation,
application and CLI tests. Existing SQL tables and replay protocols are reused.
Ruff lint/format and strict uncached mypy pass. The clean tracked-source sdist/wheel
build includes the workflow module and both existing SQL migrations, excludes private/
generated/Finder files, and supports installed `weekday --help` with offline dependencies.

The local THYAO demonstration invokes only pinned artifacts: strict mode stores
ANALYSIS_UNSAFE with no calculations; descriptive mode stores INVESTIGATE with 21 events
(18 IS, 3 OOS) and exactly the verified pure-core measurements. Same-attempt retries and
stored replay match exactly in both modes. No provider refetch, AI call or generated
source data is part of the command. Source/adjustment/publication uncertainty, hypothetical
cost/fill assumptions and the small OOS sample remain explicit limitations.

Security review: no additional credentials, arbitrary URLs, SQL migrations or dependencies
are introduced. Existing artifact integrity and parameterized repository publication apply;
provider metadata with current prices/news is excluded from report evidence. CLI storage
errors emit safe categories. Snapshot publication remains the authority for immutable
source evidence; reference identity and shared-deployment authorization remain separate.

### Technical reversal pilot verification — 2026-11-19

The pure indicator/lower-band event-study pilot passes 32 targeted tests and the full
265-test suite with isolated PostgreSQL 17. Ruff lint/format and strict uncached mypy
pass. Independent review found no actionable issue and independently passed all 32 tests.
Fixtures independently specify population variance, Wilder seeds/updates, flat and
one-sided RSI, Supertrend initialization/flips, displaced cloud values, delayed trough
confirmation, prior-only volume baseline, gap resets and invalid observed bars. Event
tests retain losses/flat returns, overlapping touches, unknown cohorts, incomplete and
missing-intermediate outcomes, pre-start warm-up and future/precision invariance.

A private pinned ASELS descriptive probe covers 2024-01-01 through 2026-09-10 with default
parameters and an explicit missing-OHLC derivative (672 rows). It yields 36 lower-band
touches. At 5 sessions, 34 outcomes are complete: 24 positive and 10 nonpositive, with mean
approximately 2.4036%; two windows are excluded for the missing 9 April 2024 session. The
confirmed-trough/high-volume cohort has 1 event; bearish-Supertrend/below-cloud has 9 events,
with 15 touches whose bearish/cloud condition is unknown. Both combined cohorts carry
small-sample flags. The independent grid retains the missing session and 39 signal dates
are excluded for missing data/Bollinger warm-up. Repeated calculation matches exactly;
indicator and classification prefixes through 2025-12-31 are identical when later history
is present. These are correlated, latest-vintage descriptive measurements without a
profitability/significance claim or strict eligibility. Capture, indicators and full
results remain private ignored artifacts; stored workflow verification is recorded below.
Clean tracked-source sdist/wheel builds include both new analytics modules and exclude
private/generated/Finder files. The installed technical core runs with offline dependency
resolution outside the repository. No additional network/credential/SQL boundary is added.

### Stored technical workflow verification — 2026-11-19

The `reversal` CLI/application workflow reuses the single-series price-quality loader
with weekday research, adds volume-unit compatibility, and publishes through existing
run/artifact storage. The full suite passes 278 tests with isolated PostgreSQL 17, including
technical cross-connection retry/replay, strict/rejected/semantic gates, gaps, provenance,
future-value invariance, safe failures and report integrity. Independent review found
no important issue and passed 46 focused weekday/technical/CLI tests. Existing weekday
strict and descriptive THYAO completed runs return exactly the same identities/report
hashes under matching-attempt recomputation, verifying preserved report behavior.

Pinned ASELS CLI execution produces strict ANALYSIS_UNSAFE without measurements and
descriptive INVESTIGATE with 36 events, exactly matching the pure calculator's recorded
output. Both modes pass matching-attempt retry and stored replay without provider/model
calls. No new dependency, migration or remote credential surface is introduced; current
provider metadata stays outside report evidence. This does not complete the remaining
technical families or establish strict historical eligibility. Source/full outputs remain
ignored private artifacts.
Ruff lint/format and strict uncached mypy pass. Clean tracked-source sdist/wheel builds
include the shared loader and both workflow modules byte-for-byte, exclude private/
generated/Finder files, and support installed `reversal --help` with offline dependencies.

### Local KAP evidence verification — 2026-11-19

The offline `import-kap` path preserves rendered local HTML and structured table evidence
without executing scripts or calling a provider/model/database. The full suite passes
302 tests with isolated PostgreSQL 17; Ruff lint/format and strict uncached mypy pass.
Tests use authored synthetic HTML, not copied source financial data.

Independent review ran 40 focused tests and identified two issues: hidden/inert ancestors
could establish evidence, and one header could be assigned to multiple tables. RED/GREEN
regressions verify subtree pruning and each table's own immediately preceding header;
the full suite passes with those fixes. UTC-normalized import time, raw hash linkage,
corruption, bounded input/depth, bilingual/nested rows, empty/zero cells, source zero spans,
descendant title preservation, safe local CLI errors and unknown publication/revision
status are checked. No historical eligibility or normalized financial fact is granted.

Two bounded official Tüpraş filing checks (IDs 1467923 and 1643116) each preserve 5 tables
and 738 direct source rows. The tested CLI inputs are DOM snapshots after normal browser
rendering; raw streamed HTTP with hidden transport nodes is rejected. Exact supplied
bytes and parsed evidence are read-verified. Raw HTTP captures, rendered snapshots and
full evidence remain ignored local artifacts. This verifies those shapes only, not all
filings, corrections, financial definitions or source rights; see
[operations and feasibility](DISCLOSURE_EVIDENCE.md).

Security review: no remote URL fetch, paid-service credentials, JavaScript evaluation or
HTML rendering in the importer. Templates/hidden-English/hidden-attribute subtrees are
excluded; 10 MiB/128-depth bounds apply. Source files are untrusted evidence, not verified
facts or instructions. The local CLI reads only an explicit path and emits safe error
categories. It does not infer timezone/public availability, retain data in Git, change
existing price research behavior or introduce a dependency/SQL migration.
Clean tracked-source sdist/wheel builds include all three importer modules byte-for-byte,
exclude source HTML/PDF/private/generated/Finder files, and support offline installed help
and actual 2026 rendered-file import (5 tables/738 rows, evidence_only).

### Reported monetary observation verification — 2026-11-19

The existing offline importer additionally publishes a linked reported-facts artifact;
schema-1 source evidence remains byte-identical for matching source/ID/import time.
The schema-2 manifest reports references and coverage counts. No new command, dependency,
SQL migration or canonical fundamental snapshot is introduced.

The full suite passes 333 tests with isolated PostgreSQL 17. Ruff lint/format and strict
typing pass. Authored fixtures cover exact Turkish numbers/title checks, missing versus
zero, precision-independent unit scaling, explicit current/prior dated contexts,
instant/YTD/quarter boundaries, contradictory labels, unsupported units/scope/layouts,
ambiguous concepts and immutable lineage. Independent review identified a segment-row
risk; five regressions were observed RED before the nondimensional/taxonomy-role guard
and GREEN with it. Segment or unproven scalar rows cannot establish consolidated totals.

Both retained rendered filing CLI checks produce 20 observations: 8 instant, 6 YTD and
6 quarter, across seven supported concepts. Each has three unsupported-statement-role
exclusions; 2025/2026 files expose 91/90 unmapped populated concepts respectively.
Matching-input/time reruns are deterministic and artifact links are read-verified.
The retained schema-1 evidence hash is unchanged. Full source/fact artifacts remain
ignored local data. These checks establish the observed shapes only; accounting basis,
publication/revision verification, canonical mappings, ratios and price reaction remain
unimplemented and historical eligibility remains false.

Clean tracked-source sdist/wheel builds contain the normalizer and import orchestration
byte-for-byte and exclude private HTML/PDF/generated/Finder files. An isolated installed
wheel runs the retained 2026 filing import with offline dependencies, producing the
schema-2 evidence-only manifest with 20 observations and three exclusions.

### Disclosure price-reaction core verification — 2026-11-19

The pure calculator has 45 authored tests; the full suite passes 378 tests with isolated
PostgreSQL 17. Ruff lint/format and strict uncached mypy pass. Hand-priced fixtures verify
stock/index/peer-median horizon returns and differences. Explicit intraday, exact-close,
after-close, weekend and supplied early-close cases pin event anchors. The cutoff excludes
unfinished closes and incomplete horizons; missing intermediate prices or an absent
fixed peer cannot silently change the comparison. Unknown/ineligible/future disclosures
have no measurements. Naive times, duplicate disclosure/peer identities, unordered dates/
close instants, invalid horizons and nonpositive/nonfinite/null prices are rejected.

UTC-equivalent and DST-fold instants, hostile ambient Decimal context, altered future
prices and appended future sessions are checked. A null-price regression was observed
RED before explicit present-cell validation and GREEN with it. No provider/model/network,
SQL, CLI, new dependency or imported evidence eligibility change is introduced. This
does not implement comparable financial changes, event-study significance, source-time/
revision certification, executable fills or the stored Scenario 4 workflow.

Independent review identified inheritance from mutable process Decimal defaults and a
non-text source-reference path. Four regressions were observed RED before explicitly
pinning all Decimal context fields/traps and applying the existing source text validator;
they pass with the fixes. Process defaults, ambient precision, rounding, exponent bounds,
flags and Inexact traps cannot alter the measurements. Source references reject bytes,
outer whitespace and control characters before reaching report serialization.

Clean tracked-source sdist/wheel builds preserve the calculator source byte-for-byte and
exclude private HTML/PDF/generated/Finder files. An isolated installed wheel with offline
dependencies reproduces the authored 10% stock return and 5-percentage-point benchmark/
peer differences, leaves unfinished 5/20-session horizons empty, and blocks the retained
20-observation KAP filing because publication/known time and eligibility are unverified.

### Stored disclosure reaction verification — 2026-11-19

The stored `disclosure-reaction` command binds archived KAP source evidence to exact
stock/index/fixed-peer snapshots using existing ArtifactStore, price-quality loader,
CompletedRun and replay. No dependency, SQL migration, financial-ratio calculation or
model/provider call is introduced in the workflow. Schema-1 source evidence is reparsed
from its pinned capture and compared before use. Source eligibility remains false;
descriptive assumptions occupy separate fields from publication/known time.

409 tests pass with isolated PostgreSQL 17; Ruff lint/format and strict uncached mypy
pass. The pure/core and stored disclosure suites cover 75 tests, including explicit
assumptions, source/price integrity, peer/role/currency/issuer gates, gaps, same-attempt
retry/conflicts, safe bounded manifest parsing and report-only replay. PostgreSQL
reconnection preserves report/run identity. Independent review passed 70 focused tests
and identified strict cutoff-day validation, independent filing/cutoff coverage checks
and ambiguous/nonexistent publication wall times. Five regressions were observed RED
then GREEN with a conservative prior-session strict cutoff, pre-conversion range checks
and UTC-round-trip/fold rejection. Each source date is checked independently.

The bounded real-data CLI probe selects TUPRS, XU100 and illustrative PETKM/SASA peers;
the peer classification and historical issuer binding are not certified. Captured daily
data spans 2024-01-02 through 2026-09-10. Explicit missing-OHLC quarantine produces
672/671/672 usable TUPRS/XU100/PETKM rows; SASA has 673. Parent captures/exclusions remain
immutable. The two retained KAP DOM filings import into the same private artifact root.

Under declared Europe/Istanbul publication timezone and 18:10/12:40 full/half-close
assumptions, strict mode returns ANALYSIS_UNSAFE without measurements and descriptive
mode returns INVESTIGATE. Both filings have complete 1/5/20-session windows; the 2026
filing's 20-session endpoint is 1 September, within the 10 September cutoff. No later
price is used. Matching-attempt retry and stored replay are identical. All captures,
manifest selections, full reports and financial values remain ignored local artifacts.
These are conditional event-study measurements, not verified historical conclusions,
accounting-compatible financial changes or executable/causal trading results.

Clean tracked-source sdist/wheel builds preserve the calculator/workflow/CLI source
byte-for-byte and exclude private HTML/PDF/generated/Finder files. An isolated installed
wheel with offline dependencies reproduces the real-data CLI attempt's exact run identity
and report, and reads the identical stored replay. No network/provider/model is needed
for either installed command; PostgreSQL and the private artifact root remain required.

### Reported margin verification — 2026-11-19

The importer publishes a separate linked derived-metrics artifact and schema-3 manifest.
Source/evidence/reported-fact references are preserved for matching source/ID/import time;
source and fact schemas remain version 1. ReportedFact resides in domain/financials.py
with its data-module re-export, keeping analytics independent of the HTML adapter.
Schema-2/3 saved manifests resolve the same source evidence for the reaction workflow.

442 tests pass with isolated PostgreSQL 17; Ruff lint/format and strict uncached mypy
pass. Independent review ran 59 focused tests and identified arithmetic range failures
and ambient Decimal capitalization affecting artifact hashes. Five regressions were
observed RED then GREEN for margin overflow/inexact underflow, difference overflow and
TL/thousand-TL artifact capitalization. Each unavailable calculation retains a reason;
unaffected metrics survive. The focused metrics/import/normalizer suites cover 64 tests.
Source/fact/metric JSON capitalization is pinned within import composition; no shared
price-report serialization contract is changed.

Both retained KAP filings produce 20 facts, 8 numeric margins (4 operating and 4 net
profit) and 4 same-filing prior-year comparisons. Default comparisons have no numeric
difference; descriptive mode produces 4 explicitly unverified margin differences.
Accounting comparability and historical eligibility remain false. Matching-input/time
reruns are identical, and original capture/evidence/fact references are unchanged.
The actual local CLI emits schema 3; all captures and full metric values remain ignored
local artifacts. EBITDA margin and Net Debt/EBITDA are explicitly unsupported.

Comparison pairing scans the bounded context set. Indexing for very wide custom
statements is deferred; the observed four-context filing profile does not require it.

Clean tracked-source sdist/wheel builds preserve the domain/normalizer/calculator/import
modules byte-for-byte and exclude private HTML/PDF/generated/Finder files. An isolated
installed wheel with offline dependencies imports the retained 2026 filing with 8 margins
and 4 descriptive differences. Recomputing the recorded price-reaction attempt using
schema-3 manifests preserves its exact run identity/report; stored replay is identical.
This verifies the existing reaction contract alongside the additional metrics artifact.

### Issuer-measurement verification — 2026-11-19

The bounded Python API accepts typed, explicitly transcribed source measurements and
publishes a standalone hash-verified evidence artifact. No PDF parser, CLI, SQL migration,
dependency, KAP schema or price-reaction contract is changed. Definitions, page accuracy,
publication/vintages and transcription remain unverified; all derived eligibility is false.

478 tests pass with isolated PostgreSQL 17; Ruff lint/format and strict uncached mypy
pass. The issuer suites cover 36 authored cases: independent EBITDA margins and TTM
leverage, negative net debt, loss EBITDA, full annual windows, quarter/YTD rejection,
source/scope/currency/accounting/price-level mismatch, ambiguous/missing inputs, arithmetic
range/default isolation and source/report integrity. Independent review passed 31 focused
tests and identified matching literal unknown accounting labels permitting leverage;
five marker regressions were observed RED then GREEN with explicit unknown-label gating.
The scientific-notation publication test was observed RED with capitalization pinning
removed, then GREEN when restored, verifying actual byte/digest independence.

Two bounded official Q2 presentations are retained privately with 28/27 pages for
2025/2026. Local text extraction and visual table review prepare twelve explicit source
observations per document. Each artifact produces four EBITDA margins, preserves two
reported leverage observations and blocks two leverage recomputations for missing
twelve-month EBITDA. Repeated identical publication returns the same ref/counts.
No financial values or source documents enter Git. This is a source-claim/derivation
proof, not automatic PDF ingestion, an independent EBITDA/net-debt definition audit or
a point-in-time historical result; see [source feasibility](ISSUER_METRICS.md#bounded-source-feasibility).

Clean tracked-source sdist/wheel builds preserve the three issuer modules byte-for-byte
and exclude private source/generated/Finder files. An isolated installed wheel with
offline dependencies reproduces both source probes with identical artifact bytes and
counts, including a lowercase ambient Decimal capitalization setting. No database,
provider request or model is required for this standalone API proof.

### Issuer transcription command verification — 2026-11-19

The strict local JSON/source importer retains original transcription bytes and composes
the existing issuer API without extracting financial values from PDFs. Its version-1
manifest references the transcription and nested publication. Decimal values are strings
in base units, dates use ISO calendar notation, all schema keys are exact and duplicate
JSON keys are rejected. Source file contents match exactly the distinct declared and
referenced SHA-256 identities; URLs are metadata only.

524 tests pass with isolated PostgreSQL 17. The 46 new cases cover authored ratio
publication, original-byte preservation, multiple-source argument ordering, strict nested
types/keys, duplicate/missing/wrong/unused sources and actual CLI retries. Missing files,
malformed/deep JSON, invalid decimal text, empty inputs and over-limit JSON/source reads
return sanitized failures. The command does not use a database or provider. Application
module absence and then nine actual missing-command failures were observed before
implementation; all cases pass with the implementation.

Two private official presentation transcriptions each produce the identical existing API
report/counts through the real command: twelve observations, four margins, two observed
ratios and two excluded leverage recomputations. No source/financial values enter Git.
Definition reconciliation, source availability/vintages, historical integration and
automatic PDF extraction remain incomplete.

Fresh review identified delayed URL validation and permissive Decimal string conversion.
Five regressions were observed RED then GREEN for leading URL whitespace, invalid ports,
underscores, surrounding numeric whitespace and non-ASCII numeric text. Input validation
rejects these before source writes; decimal syntax accepts explicit ASCII sign/exponent
notation. Ruff lint/format and strict uncached mypy pass for 84 source/test files.

Clean tracked-source sdist/wheel builds preserve importer/CLI modules byte-for-byte
and exclude private source/generated/Finder files. An offline isolated installed wheel
reproduces both real-source command manifests and report bytes, including identical
retries from outside the repository with an unusable database URL. Installed importer
bytes match the reviewed/fixed source, without a database/provider/model request.

### Disclosure issuer-evidence verification — 2026-11-19

The optional attachment composes retained issuer source claims into disclosure reaction
reports through explicit unverified issuer/filing/source-time bindings. Strict and future
attachments remain reference-only; descriptive values require inclusive aware cutoff and
filing-time bounds and nonfuture observation/price-level dates. One study declares one
issuer. No accounting comparability, source publication or historical eligibility is
inferred; price-return calculations and analytical states are unchanged.

556 tests pass with isolated PostgreSQL 17; Ruff lint/format and strict uncached mypy
pass for 87 source/test files. The 32 new cases verify read-only reproduction, forged
results/flags/counts, missing artifacts, strict/future/pre-filing exclusions, price-level
dates, issuer bindings, inclusive aware boundaries, retry conflict/replay and CLI size/
malformed/deep JSON handling. Missing loader/attachment imports and the missing CLI option
were observed RED before implementation. Deep JSON and cross-issuer study regressions
were also observed RED then GREEN. Reproduction performs no artifact writes.

A private real-source command probe attaches the two retained presentations to the two
selected KAP filings with explicit assumed source times. It includes eight issuer EBITDA
margins and blocks four leverage recomputations for unavailable twelve-month EBITDA.
Strict attachments and a source assumed after the cutoff expose no measurement values.
Without attachments the retained baseline attempt/run/report are identical. Attachment
retries and replay are identical, and price measurements match the baseline. Original
source bytes, full financial values and generated reports remain ignored local artifacts.

Fresh independent review ran 57 focused cases and identified an uncaught recursion failure
when replaying a malformed retained transcription. Application and CLI regressions were
observed RED then GREEN with shared strict JSON parsing for original/replayed inputs.
The combined issuer-evidence/attachment/disclosure suites pass 58 cases.

Clean tracked-source sdist/wheel builds preserve the five affected application/interface
modules byte-for-byte and exclude private source/generated/Finder files. An offline
isolated installed wheel reproduces the real attachment attempt with identical run ID
and report, and identical stored replay. Installed policy/loader bytes match reviewed
source. These commands require PostgreSQL plus retained artifacts but no provider/model
request; source authenticity and historical eligibility remain unverified.

### Financial evidence expansion verification — 2026-11-19

647 tests pass with isolated PostgreSQL17; Ruff lint/format and strict uncached mypy
pass across 100 source/test files. Issuer prior-year changes retain missing/ambiguous/
incompatible inputs, fixed arithmetic and source refs in separate artifacts. Explicit
disclosure comparison mode preserves strict/future gates; baseline version1/2 outputs
remain identical. The retained real source pair produces zero numeric changes because
price-level metadata is unknown, rather than inferring comparability. Authored compatible
inputs verify an independent margin difference; no source financial values enter Git.

The FX layer passes32 authored parser/domain/publication cases plus CLI/chronology checks.
Two actual official dated XML samples parse USD/EUR, retain exact source bytes and
reproduce identical API/CLI manifests for matching retrieval instants. Unit/source-time/
indicative/vintage limitations are explicit; source publication clocks remain unknown.
Wilson/Holm primitives pass30 authored numerical/invalid-input/context cases and do not
certify event independence, family selection or scenario significance.

Comparison/CLI missing-feature tests, original FX parser tests and future-observation
chronology checks were observed RED before their implementations. Source files, actual
financial values and generated reports stay private ignored artifacts.

Independent financial-batch review ran101 focused cases and identified unknown XML
charset exceptions and Holm rounding/underflow for high-precision/tiny probabilities.
Five regression cases were observed RED then GREEN. XML encoding failures normalize to
ValueError; Holm integer products are exact and singleton probabilities are preserved.
The immutable period-change artifact also records computed/excluded counts; its missing
count assertion was observed RED before the stored-count implementation.

Clean tracked-source package verification passes647 PG tests and strict mypy100; this
archive excludes in-progress untracked context work. The sdist/wheel preserves affected
module bytes and excludes private source/generated files. An offline isolated installed
CLI reproduces both actual FX manifests, the version3 comparison run and the retained
version2 baseline identically. The private full FX capture requested705 weekday dates,
including a warm-up date, and retained668 valid bulletins with37 unavailable requests;
no missing date is filled or classified as a holiday solely from HTTP failure.

### Macro/context composition verification — 2026-11-19

The tracked macro/context slice adds72 authored checks to the647-test baseline. It
extracts shared strict JSON/ref/read-only verification without changing issuer report
bytes; FX imports and context reports are reproduced from retained sources without
writes. Selection pins exact index bytes, gates strict/future/intraday observations,
normalizes source units, preserves unavailable dates and avoids single-point changes.
Malformed report modes normalize to validation errors. New loader/CLI paths and the
single-point/malformed-mode behaviors were observed RED before implementation.

Local news/WebVTT sources retain exact bytes, literal untrusted claims and fixed
unverified approval/eligibility. Source-relative timings, zero transport-map support
and declared media-duration diagnostics preserve original cues. The genuine private Fed
proof imports1,149 source captions and a separate official news extraction;17 cues extend
beyond declared video duration and remain unshifted. News/speech API and CLI manifests
are identical for matching inputs/instants. Caption availability is not inferred from
video publication/update metadata. Source documents/text/captions stay outside Git.

Actual FX history produces667 admitted observations, one pre-window exclusion and37
unavailable requests in explicit descriptive mode. Strict mode admits no values. Stock
relationship analysis, policy/CPI/Fed imports, context retrieval/commitment and approval
certification remain queued.

Fresh macro/context review passed84 focused cases and identified metadata multiplication,
quadratic malformed-markup scanning, malformed CLI Decimal durations and WebVTT whitespace/
separator fidelity. Five authored regression cases were observed RED then GREEN. Source
metadata is serialized once with cue references; markup detection excludes nested openers
from each scan, invalid durations become sanitized argument errors, and final cue spaces/
tabs survive record separation. The tracked slice has719 tests; additional untracked
trend/FX-relationship/policy work remains outside this publication boundary.

Clean tracked archive verification passes719 PostgreSQL tests, Ruff lint/format and
uncached strict mypy across111 source/test files. Offline installation from the built
wheel reproduces strict/descriptive actual FX reports, both actual context manifests
and retained issuer version2/3 outputs identically. The wheel matches tracked Python
module bytes and excludes raw source documents/captions and generated private artifacts.

### Policy and CPI verification — 2026-11-19

The policy/CPI slice adds114 authored checks. Clean tracked archive verification passes
833 tests with isolated PostgreSQL17, Ruff lint/format and strict uncached mypy125.
Source-specific parser/domain tests, missing replay/context features and CLI commands
were observed RED before implementation. Eight policy importer integrity cases and
11 review regressions were observed RED then GREEN. Fresh review identified unclosed
HTML heading binding and unchecked context publication references; closed headings and
shared exact-byte/reference checks cover both.

Private official captures import58 CBRT effective levels,11 selected Fed target ranges
and262 monthly CPI observations. CPI preserves conflicting source basis labels; no
release times or index levels are inferred. The actual policy window selects19 seed/
change records under explicit effective-clock assumptions; strict selection admits none.
Source files/values and generated reports stay ignored. Current CPI captures include
months outside the research cutoff; import does not admit them to historical analysis.

Offline isolated wheel checks reproduce actual policy/CPI import manifests and strict/
descriptive policy refs. The installed package also reproduces retained FX/context reports,
1,149 speech cues with17 alignment warnings, and issuer version2/3 outputs identically.
Wheel Python bytes match tracked source and exclude raw documents/captions/generated
private artifacts. CPI availability selection, FX/stock workflow composition and the
controlled runtime harness remain queued.

### Stored FX/stock association verification — 2026-11-19

The integrated slice adds51 authored analytics/workflow/CLI checks. Clean tracked archive
verification passes884 PostgreSQL tests, Ruff lint/format and strict mypy131. Pure pairing
and missing-feature workflow/CLI cases were observed RED before implementation. Stored
reports pin stock/macro/calendar/config inputs; strict mode blocks measurements, exact
cutoff/mode mismatches fail, completed-session clocks precede price validation and missing
fixings break adjacent pairs. Hostile Decimal serialization was observed RED then GREEN.
Fresh whole-slice review ran51 focused cases and found no actionable bugs.

A private EREGL snapshot contains673 accepted daily rows. Its retained actual CBRT proof
produces660 paired returns and13 exclusions in explicit descriptive mode. Identical
attempt retries and immutable replay reproduce the report; strict mode exposes no paired
measurements. An offline isolated wheel reproduces the same saved run/output. Wheel
module bytes match tracked source and exclude downloaded source files and the separate
untracked trend slice. No source financial values or generated reports enter Git.

Pearson association is descriptive, with minimum-sample/zero-variance guards; no causal,
predictive, independent-sample or trading-profitability claim follows. Full technical
coverage, scenario statistics/backtests, CPI availability and controlled harness/tool
composition remain required work.

### Pinned technical indicator verification — 2026-11-19

The indicator slice adds55 authored checks:28 pure trend,20 stored workflow,4 arithmetic
regressions and3 CLI cases. Clean tracked archive passes939 PostgreSQL tests, Ruff lint/
format and strict uncached mypy138. Workflow/CLI missing-feature tests were observed RED
before implementation. Four DefaultContext/range regressions were observed RED then GREEN;
OHLC calculations pin every arithmetic field and normalize unsupported ranges to ValueError.
Fresh independent review passed76 relevant cases and found no actionable defects.

Private EREGL proof stores673 requested daily observations. Latest SMA/KAMA/MACD values
have sufficient history; no financial values enter Git. Matching retries and stored replay
are identical, strict mode exposes no measurements and the isolated installed wheel
reproduces the same run/output. Installed recomputation also preserves the retained actual
ASELS strict/descriptive reversal reports byte-for-byte. Wheel module bytes match tracked
source and exclude source documents/captions/generated private data.

Confirmed pivots require right neighbors and are emitted only on confirmation; gaps
reset histories and insufficient warm-up remains null. The date-only command does not
certify intraday publication/close availability. Indicator evidence does not complete
all event families, strategy execution, scenario statistics or controlled harness work.

### Daily execution and stored Strategy A verification — 2026-11-19

The execution/SMA slice adds58 authored checks. Clean tracked source, explicitly imported
from its archived src directory, passes997 PostgreSQL tests, Ruff lint/format and strict
mypy146. Source-missing engine/application/CLI cases were observed RED before code. Pure
fixtures hand-check next-open fills, both actual fee sides, adverse slippage, gaps/stops,
terminal holdings, pending orders, missing sessions and initial-capital drawdown. Funding
rounding cannot authorize an unaffordable purchase or manufacture a flat-period gain.

Fresh core review found an aggregate fee affordability boundary; its24-unit synthetic
case was observed RED then GREEN and quantity correction checks both directions. Whole
branch review identified maximum-date endpoint overflow; the regression was observed RED
then GREEN and coverage is checked before date increment. Index points cannot be bought
as shares; that source gate and the net benchmark-return difference were observed RED
then GREEN. App tests keep research/OOS flat, preserve full warm-up and isolate future
valid price changes from research measurements. CLI retains ledgers in artifacts.

A private parameter freeze selects one unoptimized20/50 SMA experiment before its first
execution. Actual retained EREGL completes full/research/OOS evaluations with7/5/2 closed
trades. Costs/capital/stop/split are explicit; strict mode suppresses measurements. Matching
retries/replay and an offline installed wheel reproduce the same selected output. No
source financial values, performance amounts, raw captures or generated reports enter Git.
Wheel source bytes match tracked modules and exclude raw/private generated artifacts.

This is a declared technical Strategy A pilot, not a pristine holdout or statistical/
profitability claim. B–E filters, XU100 comparison, multi-instrument portfolio policy,
full risk/evaluation and controlled harness/model delivery remain required work.

### Course cohort and index comparison verification — 2026-11-19

The course/index slice adds130 authored checks. Clean tracked source, imported from its
archived src directory, passes1127 PostgreSQL tests, Ruff lint/format and strict mypy159.
Course mapping/publication/loader and index analytics/composition/CLI missing-feature cases
were observed RED before implementation. Domain/artifact digest alignment was observed
RED then GREEN; exact30 labels, six pairs/eighteen singletons and false historical/PIT
flags remain reproducible. No instrument identity history is inferred from course codes.

Fresh whole-slice review ran124 focused cases and identified that declared ref bounds
could not prevent an oversized corrupt object from being loaded. A guarded real-file
read-budget regression was observed RED then GREEN. Storage checks actual file size
before body loading and reads at most the declared size plus one sentinel; six storage
cases cover bounded corruption and malformed sizes. All accepted bytes retain hash/size
verification. Snapshot-wide structural integrity checks remain distinct from numeric
future-price isolation.

Private actual XU100 comparison retains two missing full/research dates and a complete
OOS path. Endpoint returns remain available; incomplete paths have no drawdown. Source
SMA bytes/trades remain unchanged. Strict values are blocked; identical retries/replay and
an offline installed wheel reproduce the same selected report. Installed course CLI and
read-only canonical loading also match the retained proof. Raw source values and generated
reports stay ignored; wheel module bytes match tracked source and exclude future sector
filter work. Actual KRDMD import retains its null-OHLC parent and an explicit672-row derived
snapshot with the2024-04-09 scheduled gap; no holiday/fill is inferred.

Sector entry filtering/B–E, historical identity/selection certification, full scenario/
statistical/risk validation and controlled harness/model delivery remain required work.

### Fixed-course-peer Strategy B verification — 2026-11-19

The sector slice adds54 authored checks across pure admission, retained composition and
CLI. Integrated PostgreSQL verification passes1181 tests; Ruff lint/format and uncached
strict mypy166 pass. The filter retains fixed peer coverage and missing/unknown reasons,
preserves source exits and isolates future valid peer values from research results.
The shared source verifier reproduces A without publishing source metadata.

Fresh whole-branch review found that an insufficient-history source could become a
complete flat B result. A failing regression was observed before propagating source blocks;
separate cases distinguish blocked warm-up from genuinely ready zero-crossovers. SMA
windows require at least one ready consecutive comparison; incomplete A execution also
blocks B rather than yielding valid zero returns.

A private parameter freeze declares lookback20 and minimum lag0.05 before the first actual
EREGL/KRDMD evaluation. Full/research/OOS entry counts are7/5/2; admitted counts are3/3/0,
with no unknown decisions. Closed trades are3/3/0. This single unoptimized experiment does
not establish superiority, untouched OOS significance or profitability. Strict values stay
blocked. Clean tracked archive also passes1181 PostgreSQL tests. An offline installed wheel
reproduces actual A/B/index outputs and matches all95 packaged source modules. Matching
retries/replay preserve B output and source A/index bytes; source financial
values, performance amounts, captures and generated reports remain outside Git.

Historical identity/classification, C–E filters, full scenario/statistical/risk validation,
controlled harness and actual local model training/evaluation remain required work.

### Temporal fundamental admission verification — 2026-11-19

The pure C prerequisite adds32 authored checks. Integrated isolated PostgreSQL verification
passes1213 tests with Ruff lint/format and uncached strict mypy168. Missing-module tests
were observed RED before implementation. Fixtures recompute margin and leverage from typed
reported measures and verify thresholds, unknown/future/tied clocks, stale statements,
missing latest evidence, accounting/source mismatches and fixed arithmetic settings.
Fresh review found that newer reported leverage without recomputable inputs could revive
an older passing period. Its regression was observed RED then GREEN; latest-period selection
uses raw relevant evidence, while the reported ratio remains ineligible as numeric input.

Private retained TUPRS transcription is reproduced read-only before actual-source use.
Unknown availability gives no_available_release; strict mode gives
historical_fundamental_eligibility_unverified. An explicit unverified availability assumption
still produces incompatible_required_metric_basis because required accounting evidence is
incomplete. No numeric admission changes are exposed. This is actual blocked-source
evidence, not an executed C strategy or proof of financial improvement. Clean archived
source passes1213 PostgreSQL tests. An offline installed wheel reproduces this blocked-source
proof, matches all96 packaged source modules and excludes private artifacts.

Stored B-to-C bindings, completed-close decisions, source certification, D/E filters and
full-course statistical/harness/model delivery remain required work.

### Stored fundamental Strategy C verification — 2026-11-19

The stored C slice adds26 workflow/CLI checks. Integrated isolated PostgreSQL verification
passes1239 tests, Ruff lint/format and uncached strict mypy174. Missing application and CLI
tests were observed RED before implementation. Source B/A reproduction uses read-only
artifact/repository guards. Fixtures check exact all-pass fills, all-fail flat results,
source forgery/mode/calendar/snapshot mismatch, publication-after-close exclusion, any
required unknown blocking, independent source windows and hostile Decimal contexts.
Zero-entry B periods require final-close fundamental readiness. Matching retries publish
only C metadata and immutable replay returns the same report.

Actual EREGL B sources reproduce before the C proof. No eligible issuer imports are supplied;
full/research each retain three unknown admissions and suppress performance. The zero-entry
OOS period also blocks on no_available_release rather than reporting a validated flat C
result. Strict measurements stay unavailable; retries/replay are identical and B report
bytes stay unchanged. No actual C investment performance or certified source availability
is claimed. Clean archived source also passes1239 PostgreSQL tests. An offline installed
wheel reproduces the blocked-source proof and matches all100 packaged source modules.
Fresh whole-branch review and adversarial nested write/forgery checks found no actionable
defects. Private captures, financial values and generated outputs stay outside Git.

Complete actual issuer/accounting evidence, D/E filters, full scenario/statistical/risk
validation and controlled harness/local-model delivery remain required work.

### Event-study arithmetic isolation verification — 2026-11-19

Five regressions were observed RED before correction: catch-up/weekday/reversal inherited
mutable DefaultContext traps/rounding/exponent bounds, and two extreme-return cases exposed
raw Decimal overflow. One shared boundary pins all context fields and converts unsupported
Decimal arithmetic to controlled ValueError. The focused50 event checks and full1244
isolated PostgreSQL checks pass, with Ruff lint/format and uncached strict mypy176.

Actual retained catch-up, THYAO weekday and ASELS reversal reports reproduce byte-for-byte
through read-only artifact/repository ports. No source metadata/object writes, provider
refetch or model calls occur. Formulas, event selection, source eligibility and report
schemas retain their contracts. Clean archived source also passes1244 PostgreSQL tests;
an offline installed wheel reproduces all three actual reports and matches101 packaged
source modules. Fresh independent review found no actionable defects. This validates
deterministic execution, not significance,
profitability or full course completion.

### Temporal CPI selection verification — 2026-11-19

The CPI context slice adds39 authored source/selection/CLI checks. Integrated PostgreSQL
verification passes1283 tests with Ruff lint/format and uncached strict mypy180. Missing
source loader and command cases were observed RED before implementation. Tests cover source
and selection forgery, strict value suppression, omitted/unknown/future clocks, month
completion, staleness, input ordering, numeric formatting and dishonest publication ports.

Fresh review found timezone overflow could bypass sanitized CLI errors. Five upper/lower
boundary regressions were observed RED then GREEN. Supported-zone conversion failures
produce ValueError at application boundaries. A real retained262-row CPI capture/import
reproduces without source writes. Both strict and unbound descriptive contexts expose no
active values, infer no release schedule, preserve source bytes and reproduce repeat/replay.
Clean archived source also passes1283 PostgreSQL tests. An offline installed wheel reproduces
the same blocked-source proof, matches103 packaged source modules and excludes private data.

Actual publication/revision evidence, combined macro runtime and D/E strategies, full
scenario/statistical validation and controlled harness/local-model delivery remain work.

### Combined current macro evidence verification — 2026-11-19

The bundle slice adds23 application/CLI checks. Integrated PostgreSQL verification passes
1306 tests with Ruff lint/format and uncached strict mypy184. Missing module/command cases
were observed RED before implementation. Tests check all five required components,
missing CPI, strict suppression, FX age versus policy persistence, mode/cutoff/window
mismatch, source/bundle forgery, oversized refs and read-only source/replay composition.
Fresh review identified inherited FX/policy nested reads that preceded size checks. Eight
source/context/index read-guard regressions were observed RED then GREEN; bounds apply
before loading context reports, indexes, source captures or source reports. Source capture
limits follow their existing parsers.

Actual retained FX/policy/CPI sources reproduce at the same2026-09-10 cutoff. Four descriptive
components are available; CPI without release-time assumptions remains unavailable and the
combined report is ANALYSIS_UNSAFE. Strict exposes no component values. Identical repeats
and read-only replay preserve all three context reports. No provider/model call or causal,
complete-history or Strategy D performance claim follows. Private values and reports stay
outside Git. Clean archived source also passes1306 PostgreSQL tests. An offline installed
wheel reproduces actual composition and matches all105 packaged and installed source modules.

Strategy D/E admission, complete source/time evidence, scenario/statistical evaluation and
controlled harness/local-model delivery remain required work.

### Stored macro Strategy D verification — 2026-11-19

The macro strategy slice adds38 authored pure/application/CLI checks. Integrated isolated
PostgreSQL verification passes1344 tests, Ruff lint/format and uncached strict mypy191.
Missing module/command cases were observed RED before implementation. Hand-checked
indicative spreads and percent ceilings remain explicit experimental rules. Tests check
threshold equality/failure, missing components, fixed arithmetic, exact nested C sources,
per-session cutoff/mode/window/age policies, partial-unknown blocking, no-entry readiness,
source/bundle forgery, unchanged fills/exits and later-value independence for research.

Fresh independent review ran38 focused checks and found no actionable defects. Actual
retained C source reports reproduce in both strict/descriptive modes. No per-decision
eligible macro evidence is supplied; inherited C/fundamental blocks keep every D performance
value unavailable. Matching retry/replay preserves C bytes and does not reuse a final-cutoff
bundle for earlier signals. This proof certifies blocked-source behavior, not actual D
decisions, optimized thresholds or investment performance. Clean archived source also passes
1344 PostgreSQL tests. An offline installed wheel reproduces the same actual blocked-source
proof and matches all109 packaged/installed source modules. Private values/reports stay ignored.

Contextual E, complete real issuer/CPI publication/vintage evidence, scenario/statistical/
risk evaluation and controlled harness/local-model delivery remain required work.

### Retained observed context verification — 2026-11-19

The context slice adds38 authored source/selection/CLI checks. Integrated PostgreSQL
verification passes1382 tests, Ruff lint/format and uncached strict mypy196. Missing loader,
selection module and command cases were observed RED before implementation. Tests cover
read-only exact news/speech reproduction, source/text/timing/approval forgery, pre-read
bounds, unknown/future/invalid assumed availability, strict suppression, whole-item budgets,
duration exclusions, source/query ordering, untrusted injection-like text and bounded CLI.

Fresh review found large cue identifiers could inflate a successful report beyond its
replay size limit. A nine-source1.9MB cue-ID regression was observed RED then GREEN. IDs
remain in original source reports and selected rows carry locators; literal text and timings
stay intact. Serialized report size is checked before publication. The source capture and
selection/replay bounds remain enforced without truncating claims.

Actual retained Fed news and1,149 caption cues reproduce without source writes. An explicit
unverified news-availability assumption permits one observed news item; caption availability
is unknown and no caption is selected. Strict exposes no claim text. Matching repeats and
read-only replay preserve source report bytes; approval stays unverified, committed evidence
is empty and E eligibility false. No historical caption time, instructor approval or source
claim truth is inferred. Clean archived source also passes1382 PostgreSQL tests. An offline
installed wheel reproduces the same actual source/selection proof and matches all111
packaged/installed source modules. Financial text/captures and generated reports stay outside Git.

Source approval/temporal certification, harness evidence commitment/corroboration, full E
backtests and remaining scenario/statistical/local-model delivery remain required work.
