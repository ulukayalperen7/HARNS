# HARNS — Development

**Status:** Reconciled planning baseline; ready for ADR review

Owns contributor, Git, testing, review and documentation-maintenance workflow.

## 1. Purpose

This document defines how HARNS will be developed collaboratively and safely.

It focuses on repository workflow, ownership, code quality, reviews, tests, documentation, architectural decisions, and change discipline.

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

---

## 3. Current Development Phase

The project is currently in:

```text
Architecture / Planning
```

Application implementation should not begin until the core planning documents are sufficiently stable.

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
  adr/
```

---

## Documentation Ownership

Each contract has one authoritative owner. Elsewhere, summarize its purpose and link to that owner instead of maintaining another schema/state list.

| Document | Owns |
|---|---|
| [VISION_SCOPE](VISION_SCOPE.md) | Goals, course/personal scope, non-goals and course-source alignment |
| [ARCHITECTURE](ARCHITECTURE.md) | Module ownership and inward dependencies |
| [DOMAIN_MODEL](DOMAIN_MODEL.md) | Canonical terminology and conceptual entities |
| [DATA_AND_PROVENANCE](DATA_AND_PROVENANCE.md) | Data contracts, time, provenance, snapshots and storage policy |
| [RESEARCH_AND_BACKTESTING](RESEARCH_AND_BACKTESTING.md) | Scenario/strategy/evaluation methodology |
| [AI_AND_HARNESS](AI_AND_HARNESS.md) | States, agents, evidence workflow, verification, memory and replay |
| [ROADMAP](ROADMAP.md) | Dependencies, milestones and deferred capability backlog |
| [DEVELOPMENT](DEVELOPMENT.md) | Contributor, Git, review, verification and maintenance workflow |
| [OPEN_QUESTIONS](OPEN_QUESTIONS.md) | Unresolved decisions and their decision deadlines |
| [ADR process](adr/README.md) | Accepted decision records and their consequences |

README is the entry point, not a second specification. ADRs explain why a significant decision was accepted; the owning document describes the current contract.

### Local course references

`/local_reference/` is Git-ignored. Treat all course originals/scripts as read-only supporting material: do not edit, move, execute as project code, stage or commit them. Record source filename and section/page in documentation where useful. The portable scope summary is in [course alignment](VISION_SCOPE.md#course-reference-alignment).

Reference scripts and slides are educational examples, not verified production contracts. Review their timing, adjustment, missingness and statistical assumptions before any approved reuse. Do not select dependencies merely because a slide installs them.

## 4. Collaboration Model

The project is developed collaboratively.

Both contributors should understand the overall system even if implementation ownership differs.

Likely areas of focus may include:

```text
Contributor A
  architecture
  harness
  AI integration
  system integration

Contributor B
  data
  scenarios
  backtesting
  analytical tests
```

This is not a permanent ownership boundary.

Important modules should not become understandable by only one person.

---

## 5. Git Workflow

Use feature branches.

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

Avoid direct implementation work on `main`.

Examples:

```text
docs/architecture-v1
feature/price-provider
feature/scenario-sector-catchup
fix/timezone-normalization
refactor/evidence-contract
```

---

## 6. Pull Requests

Significant changes should be merged through a pull request.

A PR should explain:

- what changed,
- why,
- which issue or requirement it addresses,
- affected modules,
- tests performed,
- documentation changes,
- known limitations.

Architecture-changing PRs should link to an ADR or open question where relevant.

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

Important accepted architectural decisions belong in:

```text
docs/adr/
```

Follow the authoritative [ADR process](adr/README.md) for status, content and review. Do not duplicate the record template here.

Example names:

```text
0001-use-modular-monolith.md
0002-use-sqlite-and-parquet.md
0003-keep-mcp-outside-core.md
```

Do not create ADRs for trivial implementation details.

---

## 9. Open Questions

Unresolved decisions belong in:

```text
docs/OPEN_QUESTIONS.md
```

Do not silently resolve an open question inside implementation code.

Examples:

- personal execution-record workflow,
- broker synchronization,
- ML framework,
- UI technology,
- background/event processing,
- final data provider for live use.

When a question is resolved:

1. document the decision,
2. create an ADR if architecturally important,
3. update affected planning documents,
4. then implement.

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
- financial assumptions are explicit.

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
- model calls,
- retries.

Do not log:

- API keys,
- passwords,
- broker credentials,
- sensitive tokens.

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
- canonical schemas.

### Integration Tests

For:

- provider -> normalize -> store,
- scenario -> backtest -> evidence,
- harness state transitions,
- replay.

### Regression Tests

For:

- previously fixed financial bugs,
- look-ahead issues,
- changed strategy behavior,
- provider schema changes.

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
- snapshot publication interruption/retry behavior,
- independent lifecycle, research assessment and human review,
- confirmation-time events, overlapping outcomes and OOS boundary leakage.

---

## 18. Test Data

Prefer small deterministic fixtures for unit tests.

Do not make every test depend on live internet access.

Provider integration tests may use controlled snapshots.

This reduces flaky tests and improves reproducibility.

---

## 19. Live Provider Tests

External provider tests should be separated from normal fast tests because providers may:

- be unavailable,
- rate-limit,
- change schema,
- require credentials,
- return different latest data.

A provider failure should not automatically make unrelated analytics tests fail.

---

## 20. Formatting, Linting, and Typing

The repository should eventually enforce:

- consistent formatting,
- linting,
- static/type checking where practical,
- test execution.

Specific tools are intentionally not selected in this document yet.

Tool selection should be recorded when implementation begins.

---

## 21. Python Environment

The course implementation is Python-based.

The project should use an isolated environment.

Dependency management will be selected during implementation setup.

Do not manually install undocumented dependencies into the repository workflow.

---

## 22. Configuration

Runtime configuration should be externalized.

Examples:

- provider settings,
- dataset paths,
- model provider selection,
- logging level,
- research defaults.

Secrets must remain outside version control.

Configuration should not become a hidden substitute for explicit domain logic.

---

## 23. Data in Git

Do not commit large generated financial datasets.

Git should contain:

- source code,
- documentation,
- small test fixtures,
- schema definitions,
- reproducibility metadata where appropriate.

Git should generally not contain:

- large OHLCV datasets,
- generated Parquet,
- raw downloads,
- local SQLite DBs,
- secrets,
- temporary notebooks,
- model caches.

---

## 24. Notebook Policy

Notebooks may be useful for:

- exploration,
- teaching,
- research validation,
- course demonstration.

Important reusable logic should migrate into tested Python modules rather than remain only inside notebooks.

A notebook should consume project code, not become the only implementation.

---

## 25. Experimental Code

Experiments should not silently become production logic.

An experiment should record:

- question,
- dataset,
- parameters,
- result,
- conclusion,
- limitations.

If an experiment becomes part of the system, its logic should be promoted into normal modules with tests and versioning.

---

## 26. AI-Assisted Development

AI tools may help with:

- coding,
- tests,
- refactoring,
- documentation,
- research.

Developers remain responsible for:

- correctness,
- architecture,
- financial interpretation,
- security,
- final code review.

AI-generated code must not be merged because it "looks correct".

---

## 27. Prompt / AI Output Documentation

The course requires materially used AI assistance to be documented.

Important prompts or generated analysis used in the final project should be preserved where permitted for reporting and reproducibility. Week 1's AI-use policy places materially used prompts/outputs in the course appendix. Preserve original approved runtime AI inputs/outputs under [replay policy](AI_AND_HARNESS.md#18-decision-log-and-replay); do not include secrets or restricted source content.

This does not mean every casual AI interaction must become a repository artifact.

---

## 28. Dependency Discipline

Before adding a dependency, ask:

- Does it solve a real current problem?
- Is the capability difficult to implement correctly ourselves?
- Is it actively maintained?
- Does it create vendor/framework lock-in?
- Can it remain behind an adapter?

Avoid adding frameworks only because they are popular.

---

## 29. Framework Policy

Agent frameworks, web frameworks, databases, event systems, and ML frameworks should be introduced only after the relevant boundary is understood.

Examples currently deferred:

- LangGraph,
- CrewAI,
- AutoGen,
- Google ADK,
- database migration infrastructure,
- complex ML frameworks,
- full web UI frameworks.

Deferred does not mean rejected.

It means the requirement must justify the dependency.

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

Before merging code that touches:

- credentials,
- external URLs,
- file downloads,
- AI tool execution,
- broker/account integration,
- user-provided content,

perform an explicit security review.

The initial project must not contain real broker execution.

---

## 32. Documentation Update Rules

Update documentation when:

- architecture changes,
- a previously open question is resolved,
- a provider contract changes,
- a scenario definition changes,
- a major storage decision changes,
- a workflow/gate changes,
- project scope changes.

Do not duplicate the same detailed specification in multiple documents.

Prefer links between documents.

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

Until planning documents are sufficiently agreed:

> **Do not let implementation decisions silently define the architecture.**

Architecture decisions should be discussed, documented, and then implemented.
