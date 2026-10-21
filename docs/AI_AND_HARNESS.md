# HARNS — AI and Harness

**Status:** Reconciled planning baseline; ready for ADR review

Owns harness states, agent/evidence workflow, verification, memory and replay. [DOMAIN_MODEL](DOMAIN_MODEL.md#canonical-terminology) owns canonical meanings and [ARCHITECTURE](ARCHITECTURE.md#5-recommended-module-boundaries) owns module boundaries.

## 1. Purpose

This document defines how AI reasoning, deterministic tools, the stateful harness, MCP, evidence, memory, risk gates, and human review interact inside HARNS.

The objective is to use AI as a controlled reasoning layer around reproducible financial analysis rather than as an unconstrained source of financial facts.

---

## 2. Main Principle

> **Agent thinks. Harness controls.**

The AI agent may decide what analysis appears useful.

The harness decides:

- whether that step is allowed,
- whether required data exists,
- whether data quality passed,
- whether the requested tool is permitted,
- whether a backtest is required,
- whether sufficient evidence exists,
- and whether a strong conclusion is allowed.

This is the central control model of HARNS.

---

## 3. Separation of Responsibilities

Use the [canonical definitions](DOMAIN_MODEL.md#canonical-terminology) for Tool, Scenario, Strategy, Agent, Harness and MCP.

Deterministic tools retrieve captured facts, calculate indicators, evaluate events/rules and verify structured claims. Scenarios consume canonical inputs without invoking an LLM. Agents propose permitted plans, interpret approved evidence and explain uncertainty.

The harness authorizes calls, enforces state/artifact requirements, applies gates and records human review. Agent proposals never grant themselves permission. External MCP calls pass the same application controls as local calls.

---

## 4. Why the Harness Exists

Without a harness, an LLM may:

- guess a metric,
- skip data validation,
- mix current and historical information,
- use future data in a backtest,
- ignore weak sample sizes,
- produce different conclusions from the same data,
- forget to preserve evidence,
- overstate confidence.

HARNS therefore treats AI reasoning similarly to a controlled engineering pipeline.

A strong conclusion should not be generated if required validation failed.

---

## 5. Harness State Machine

Three independent axes must remain separate:

| Axis | Owner and meaning |
|---|---|
| Run lifecycle | This section: operational progress/termination |
| Research assessment | [DOMAIN_MODEL §37](DOMAIN_MODEL.md#37-final-research-status): measured support, contradiction, uncertainty or data block |
| Human review/disposition | [Human Review](#19-human-review): a person's response to the result |

Reference normal lifecycle:

```text
CREATED
  -> QUESTION_VALIDATED
  -> PLAN_APPROVED
  -> DATA_ACQUIRED
  -> DATA_QUALITY_CHECKED
  -> ANALYSIS_EXECUTED
  -> HISTORICAL_EVALUATION_EXECUTED
  -> EVIDENCE_ASSEMBLED
  -> RISK_REVIEWED
  -> AI_EXPLANATION_GENERATED
  -> CLAIMS_VERIFIED
  -> HUMAN_REVIEW_PENDING
  -> CLOSED
```

`FAILED` and `CANCELLED` are terminal operational states, reachable from active stages under the rules below. Research `INCONCLUSIVE` and human `REJECT` are not lifecycle states.

Historical evaluation records whether an event study or strategy backtest ran. Each run type declares required stages. A descriptive run may not need strategy evaluation; a strong historical-pattern/strategy claim requires its declared historical verification. Early deterministic slices may omit AI. Record optional stages as skipped with a policy/reason, not as falsely completed.

The course's finer-grained loads/technical/sector/context/strategy-preview steps are explicit plan steps and RunEvents within these stages. Before full-course evaluation, required layers and A–E strategy previews must be present; this condensed lifecycle does not remove course requirements.

---

## 6. State Transition and Operational Rules

Each transition checks allowed prior state, actor, required artifacts, applicable gate results and the versioned run-type policy. The harness is the only authority for state changes.

- **Plan approval:** a human approves a new/changed research configuration, or a recorded pre-approved template is authorized by policy. The agent may propose a plan but cannot approve its own new permissions.
- **Safe retries:** identify each operation/attempt by run, stage, inputs and versions. Reuse an already completed matching result; do not duplicate published snapshots, explanations or review records. Record failures/retries and bounded retry limits. Changed inputs/configuration require a new linked run.
- **Technical failure:** after allowed recovery is exhausted, enter `FAILED` with the reason and completed artifacts preserved. Do not fabricate an assessment.
- **Cancellation:** stop scheduling new work, record `CANCELLED`, and preserve completed artifacts. Incomplete outputs are not accepted inputs to later stages.
- **Gate failure:** invalid data/leakage produces a blocked research assessment; inadequate evidence may produce an inconclusive assessment. Record skipped dependent stages and route a factual diagnostic report to review/closure. This is a valid research outcome, distinct from an operational crash.
- **Optional stages:** only the run-type policy can allow a skip. Agent convenience is not a reason to skip a required backtest, quality gate or verification.
- **Closure:** completed artifacts and assessment are immutable. Subsequent review/history is append-only, and changed analysis creates a child run.

Append-only `RunEvent` records contain actor, prior/new lifecycle state, time, attempt and artifact/gate references. Commit the event and corresponding lifecycle update together in local storage. No full event-sourcing system is required.

---

## 7. Research Run

Use the authoritative [ResearchRun entity](DOMAIN_MODEL.md#22-research-run). It pins snapshot IDs, scenario/strategy/configuration versions, temporal policy, evidence, assessments and review references.

All three state axes remain independently inspectable. For example, a `CLOSED` run may retain assessment `SUPPORTED` and review `REJECT`: the reviewer disagreed with acting on the finding, without changing the measurement.

Educational analytical labels such as WATCH or ANALYSIS_UNSAFE are governed by [research reporting](RESEARCH_AND_BACKTESTING.md#34-research-result), not interchangeable state fields.

---

## 8. Tool Permissions

An agent must not receive unrestricted Python or shell access through the financial harness.

Only approved tools should be visible.

Example tool inventory:

```text
resolve_instrument
get_price_history
get_sector_peers
calculate_indicators
calculate_support_resistance
get_fundamentals
get_macro_context
get_disclosures
get_context_items
run_scenario
run_backtest
build_evidence_bundle
get_research_run
get_evidence
compare_runs
```

Some tools may require an active research-run context.

The harness must reject invalid calls.

---

## 9. MCP

The [canonical MCP boundary](DOMAIN_MODEL.md#canonical-terminology) exposes selected HARNS capabilities to compatible AI clients.

It is not HARNS's internal communication mechanism.

Conceptually:

```text
External AI Host
      |
      v
     MCP
      |
      v
HARNS MCP Adapter
      |
      v
Application / Harness
```

MCP must not bypass:

- permissions,
- run state,
- quality gates,
- evidence requirements.

The initial MCP surface should be small and mostly research-oriented.

---

## 10. Agent Roles

The course material identifies logical roles such as:

- Financial Orchestrator
- Market & Sector Analysis
- Fundamental & Macro Analysis
- News & Speech Intelligence
- Strategy & Backtest
- Risk & Data Quality

The full course MVP represents these as logical reasoning roles, with role-specific instructions and structured assessments.

This does **not** require six autonomous AI processes.

A simpler initial design may use:

```text
one LLM gateway
+ different role instructions
+ different structured schemas
+ deterministic tools
+ one controlled harness
```

This avoids unnecessary agent-to-agent complexity while preserving specialization.

---

## 11. Agent Output Contracts

Agents return validated structured assessments: summary, claims, supporting/contradicting evidence references, uncertainties and questions. Final explanations include conclusion, why, risks, limitations and evidence references.

Each verifiable claim identifies its evidence and, where applicable, structured value/unit/period. Narrative interpretation must be marked as interpretation. An agent cannot upgrade a deterministic blocked/inconclusive assessment by writing confident prose or treating model confidence as a calibrated probability.

The stored [AIExplanation](DOMAIN_MODEL.md#35-ai-explanation) preserves original approved input/output and verification outcome; final publication requires [claim verification](#14-claim-verification).

---

## 12. Evidence Model

[DOMAIN_MODEL](DOMAIN_MODEL.md#canonical-terminology) owns Observed Context and Committed Evidence definitions, along with [EvidenceItem](DOMAIN_MODEL.md#29-evidence-item) and [EvidenceBundle](DOMAIN_MODEL.md#30-evidence-bundle).

The evidence service assembles candidates from deterministic results and verified context. The harness applies a versioned selection policy to commit evidence for an identified hypothesis/claim. Agents may propose selections, but cannot hide required contradictory findings or approve unsupported facts.

Record selection policy/version, selector, time and inclusion/exclusion rationale. The observed context remains inspectable; final factual/numerical claims require approved committed evidence. A source quote may establish that a speaker made a claim; it does not establish the financial claim's truth.

Structured evidence carries value, unit and period where applicable, plus source/artifact references and a locator into the relevant output. Material contradictory evidence must not be intentionally omitted because it weakens the conclusion.

---

## 13. Supporting and Contradicting Evidence

Evidence must not be treated as one-sided.

A hypothesis may have:

```text
Supporting Evidence
  E1
  E2
  E3

Contradicting Evidence
  E4
  E5
```

A strong system should preserve both.

The agent's role is to explain the tension, not hide it.

---

## 14. Claim Verification

After AI generation and before accepting the explanation, deterministic verification checks the claims that can be verified:

- referenced evidence exists, is committed for the run and matches the claim/hypothesis;
- numerical values, units, rounding tolerance, period and sample counts match approved artifacts;
- source/snapshot/benchmark/universe references resolve to the recorded versions;
- required caveats and material contradictions remain represented;
- temporal eligibility was established by the underlying data/research gates.

A verifier does not infer truth from fluent prose or claim to validate every interpretation. Unsupported numerical/provenance claims prevent publication. A bounded regeneration can create a new output attempt with verification records; persistent failure leaves the measured result intact and produces a diagnostic/manual-review outcome without an approved AI explanation.

`CLAIMS_VERIFIED` records successful verification. When AI is legitimately omitted, its generation/verification stages are recorded as not applicable; data/evidence gates still apply.

---

## 15. Data Quality Gates

Checks cover missing/duplicate bars, incorrect identity, publication/availability gaps, unknown adjustment basis, currency/unit mismatch, stale data, unavailable provider coverage and unsupported capabilities.

Gate outputs remain separate from research assessment and lifecycle. The course vocabulary is `PASS`, `PASS_WITH_WARNINGS`, `INVESTIGATE`, `ANALYSIS_UNSAFE`, `HARD_BLOCK`.

- Hard leakage, broken identity or critical alignment failures block affected research and may yield `BLOCKED_BY_DATA_QUALITY`.
- Missing required capabilities/coverage blocks the affected scenario with an explicit reason.
- Optional sparse news or uncertain transcripts can remain warnings if the scenario permits their omission.
- Small samples/peer sets restrict assessment strength under scenario policy; they never justify fabricated evidence.

Use [data validation](DATA_AND_PROVENANCE.md#26-data-quality) and [minimum research protocol](RESEARCH_AND_BACKTESTING.md#minimum-research-protocol) for the governing rules.

---

## 16. Statistical / Research Gates

Examples:

- minimum event count,
- transaction-cost inclusion,
- benchmark comparison,
- out-of-sample evaluation,
- regime stability,
- leakage check,
- multiple-testing warning,
- insufficient peer count.

A high historical return based on one event should not be treated as strong evidence.

---

## 17. Memory

HARNS should distinguish three forms of memory.

### Temporal Memory

Time-series facts.

Examples:

- price history,
- volume history,
- indicator history,
- quarterly fundamentals,
- FX,
- rates,
- inflation.

### Episodic Memory

Past research cases.

Examples:

```text
question
-> scenario
-> evidence
-> backtest
-> AI explanation
-> human review
-> later outcome
```

### Procedural Memory

Workflow and rules.

Examples:

- allowed transitions,
- risk policies,
- scenario requirements,
- evidence rules,
- tool permissions.

These types should not be collapsed into one generic "memory" blob. They map to versioned data, append-only run records and versioned policies; no separate memory infrastructure is required.

Historical reasoning must not retrieve later outcome evaluations, reviews or episodes as if they were known at T. Apply [visibility policy](DATA_AND_PROVENANCE.md#15-time-semantics) to retrieved facts and record the policy/version used. A modern reinterpretation is labeled separately under replay semantics.

---

## 18. Decision Log and Replay

The log preserves pinned snapshots, publication/availability metadata, scenario/strategy/tool/configuration versions, approved inputs, tool outputs, observed and committed evidence, gates, assessment, original AI response and human reviews.

Three operations have different guarantees:

| Operation | Contract |
|---|---|
| VIEW REPLAY | Show exactly the stored historical artifacts/results and associated review history. No refetch or model call. Missing artifacts are reported. |
| DETERMINISTIC RECOMPUTE | Re-run calculations with the original snapshots, parameters, versions and environment where available. Store a separate recomputation record and compare outputs; unavailable versions/dependencies limit the guarantee. |
| NEW AI REINTERPRETATION | Ask a current model to interpret historical approved evidence. Store a new linked interpretation; this does not reproduce the historical AI answer. |

Store original approved AI input and output, provider/model, relevant model settings, prompt/schema versions and verification results. Version names alone are insufficient to recover an original response.

Current models may contain hindsight knowledge. Even with time-filtered evidence, new reinterpretation is not equivalent to original-time reasoning and cannot establish historical predictive skill. Later outcome evidence must remain separate from original-time inputs.

Neither recomputation nor reinterpretation rewrites a completed run. Re-fetching produces a new snapshot, not a replacement input for the old result.

---

## 19. Human Review

A reviewer records disposition and reason/notes separately from the measured assessment. Human rejection cannot rewrite the assessment.

Initial concepts are `ACCEPT`, `REJECT` and `REQUEST_MORE_ANALYSIS`; the final vocabulary and optional modify/ignore actions remain in [OPEN_QUESTIONS](OPEN_QUESTIONS.md#course-mvp). "Modify" must not mean editing measured historical results.

Requesting more analysis records the request and closes the current review cycle; changed parameters, data, evidence or question start a linked child run. New reviews/annotations are append-only. Acceptance never creates an actual transaction or broker action.

---

## 20. Outcome Evaluation

HARNS should eventually support evaluating previous research outcomes.

Example:

```text
Run:
  "ASELS technical reversal candidate"

Evaluation horizon:
  20 trading days

Later:
  instrument return
  benchmark return
  maximum drawdown
  scenario-specific outcome
```

Outcome evaluation should create a new record rather than modify the original run.

This allows historical accountability.

---

## 21. Controlled Learning

HARNS may learn from previous outcomes, but rules must not mutate automatically without evaluation.

Preferred process:

```text
past failure / success
      |
      v
postmortem
      |
      v
proposed rule change
      |
      v
new strategy version
      |
      v
backtest
      |
      v
out-of-sample test
      |
      v
risk / quality review
      |
      v
human approval
```

This reduces uncontrolled overfitting.

---

## 22. Machine Learning

ML is optional and not required for the course MVP. Future models may supply a [Model Signal](DOMAIN_MODEL.md#42-model-signal) behind a bounded analytical interface. Outputs remain evidence subject to historical evaluation, gates and human review.

Problem, framework and exact schema remain [post-MVP decisions](OPEN_QUESTIONS.md#post-mvp).

---

## 23. LLM Provider Abstraction

HARNS should not depend directly on one model vendor throughout the codebase.

Conceptually:

```text
LLMProvider
  generate_structured(...)
```

Possible adapters later:

```text
OpenAIAdapter
AnthropicAdapter
GeminiAdapter
LocalModelAdapter
```

The harness and application should depend on the abstraction, not on vendor SDK details.

---

## 24. Agent Frameworks

Frameworks such as LangGraph, CrewAI, AutoGen, Google ADK, or OpenAI Agents SDK may be evaluated later.

The initial reference implementation should keep HARNS state, permissions, evidence, and gates under direct project control.

If an agent framework is introduced later, it should be an implementation detail behind HARNS contracts rather than a replacement for the domain architecture.

This remains an architectural decision to revisit when the native harness becomes sufficiently defined.

---

## 25. Prompt and Model Versioning

Follow the original-input/output and model/configuration/prompt/schema requirements in [Decision Log and Replay](#18-decision-log-and-replay). Retain every generated attempt's verification outcome; an unverified output must not be confused with the approved explanation.

Sensitive secrets and restricted source content must not be copied into model metadata or logs.

---

## 26. Security

External text must be treated as untrusted input.

News, webpages, social posts, and transcripts may contain:

- incorrect claims,
- misleading instructions,
- malicious prompt injection,
- stale information.

Context ingestion must separate:

```text
source content
```

from:

```text
system/tool instructions
```

External content must never be allowed to redefine tool permissions or harness rules.

---

## 27. Observability

From the first relevant slice, record run identity, pinned inputs, state/attempt transitions, tool outputs/failures, provider warnings, evidence/gates and replay references. Model calls and verification attempts become required when AI is added.

Duration, call counts, retries and available token/cost metadata support the course harness experiments. Additional operational monitoring can follow actual needs; no external tracing platform is required.

---

## 28. Course Harness Experiments

The full course includes experiments comparing these progressively controlled systems (project specification §30):

```text
A — Raw LLM
B — LLM + Tools
C — Tools + Stateful Harness
D — C + Evidence + Quality Gate
E — D + Memory + Human Review
```

HARNS should preserve enough instrumentation to compare these configurations without rewriting the entire system.

Run these as explicitly labeled offline experiment configurations against fixed permitted inputs. Raw-LLM or reduced-gate variants are measurements of weaker controls, not options that disable safeguards in normal HARNS runs. They cannot acquire unrestricted shell/network/order capabilities or publish their output as an approved research explanation. Keep experimental outputs separate from normal committed evidence and record configuration, model, input and evaluation versions.

Potential evaluation categories include:

- numerical hallucination,
- invalid tool calls,
- unsupported conclusions,
- evidence completeness,
- reproducibility,
- backtest correctness,
- workflow latency,
- tool-call count.

---

## 29. Full Course MVP Scope

The full course MVP should include the following; the [first vertical slice](ROADMAP.md#first-vertical-slice) intentionally implements only its prerequisites:

- one controlled harness,
- deterministic tools,
- the four course scenarios,
- evidence bundles,
- quality/risk gates,
- one LLM gateway,
- structured explanations,
- human review,
- replayable logs,
- MCP exposure for approved operations.

It should not initially include:

- unrestricted agents,
- agent swarms,
- autonomous real-money execution,
- automatic strategy mutation,
- live broker access,
- complex workflow frameworks unless justified.

---

## 30. Success Criteria

The AI/harness design is successful if:

- deterministic facts remain outside free-form LLM reasoning,
- invalid workflow steps are blocked,
- the same run can be explained and replayed,
- evidence is inspectable,
- contradictory evidence is preserved,
- weak research produces weak/inconclusive conclusions,
- external AI clients cannot bypass HARNS rules,
- and future models/frameworks can be changed without rewriting the research core.
