# HARNS — AI and Harness

**Status:** Draft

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

### Deterministic Tools

Tools calculate or retrieve bounded facts.

Examples:

- load price history,
- calculate RSI,
- calculate MACD,
- calculate KAMA,
- calculate sector-relative return,
- read fundamentals,
- calculate valuation metrics,
- detect events,
- run backtests,
- calculate risk metrics,
- verify numerical claims.

Tools should return structured results.

### Scenarios

Scenarios define research questions.

Examples:

- sector laggard catch-up,
- weekday pattern,
- technical reversal,
- quarterly fundamental reaction.

Scenarios should not call an LLM.

### Agents

Agents interpret approved structured results.

They may:

- understand a user's research question,
- propose an analysis plan,
- compare evidence,
- identify contradictions,
- summarize uncertainty,
- explain results,
- produce structured research memos.

### Harness

The harness controls the complete workflow.

It owns:

- state,
- transitions,
- permissions,
- gates,
- evidence requirements,
- agent invocation,
- logging,
- replay,
- human-review boundaries.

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

The exact implementation may evolve, but the reference workflow should be explicit.

Recommended states:

```text
CREATED
  |
  v
QUESTION_VALIDATED
  |
  v
PLAN_APPROVED
  |
  v
DATA_ACQUIRED
  |
  v
DATA_QUALITY_CHECKED
  |
  v
ANALYSIS_EXECUTED
  |
  v
BACKTEST_EXECUTED          # when required
  |
  v
EVIDENCE_ASSEMBLED
  |
  v
RISK_REVIEWED
  |
  v
AI_EXPLANATION_GENERATED
  |
  v
HUMAN_REVIEW_PENDING
  |
  +------> ACCEPTED
  +------> REJECTED
  +------> INCONCLUSIVE
  |
  v
CLOSED
```

Not every research question requires every state.

For example:

- a descriptive historical summary may not require a backtest,
- a proposed trading rule does require historical evaluation.

The harness must explicitly know which states are required for each run type.

---

## 6. State Transition Rules

Each transition should define:

- allowed previous states,
- required artifacts,
- required gate results,
- actor,
- transition timestamp,
- failure behavior.

Example:

```text
ANALYSIS_EXECUTED
    |
    | requires:
    | - validated dataset
    | - scenario output
    | - no hard quality failure
    v
BACKTEST_EXECUTED
```

If a hard gate fails, the system should normally produce a valid blocked or inconclusive research result rather than crash.

---

## 7. Research Run

A research run is the main auditable unit of analysis.

Conceptually:

```text
ResearchRun
  run_id
  question
  instrument_or_universe
  scenario
  as_of
  dataset_versions
  tool_versions
  scenario_version
  model_version
  prompt_version
  state
  metrics
  evidence
  warnings
  backtest
  AI_explanation
  human_review
  final_status
```

Possible final statuses should include at least:

- `SUPPORTED`
- `WEAKLY_SUPPORTED`
- `CONTRADICTED`
- `INCONCLUSIVE`
- `BLOCKED_BY_DATA_QUALITY`

The main output should not be reduced to a simple BUY or SELL action.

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

MCP is a protocol adapter that exposes selected HARNS capabilities to compatible AI clients.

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

HARNS may model these as logical reasoning roles.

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

Agent outputs should be structured and validated.

Example:

```text
MarketAssessment
  summary
  supporting_evidence_ids
  contradicting_evidence_ids
  uncertainties
  questions
```

```text
FinalExplanation
  conclusion
  why
  risks
  limitations
  evidence_ids
  confidence_label
```

The agent should not calculate financial metrics in free text if a deterministic tool exists.

---

## 12. Evidence Model

HARNS should distinguish between everything the system observed and the smaller set of facts that support a conclusion.

### Observed Context

Potentially large.

Examples:

- RSI,
- MACD,
- SMA,
- sector returns,
- fundamentals,
- FX,
- interest rates,
- disclosures,
- news,
- transcript claims,
- historical events.

### Committed Evidence

Explicitly selected evidence used to support or challenge a conclusion.

Example:

```text
E1: stock is 7.8% behind its sector median
E2: KAMA slope turned positive
E3: revenue growth improved
E4: 14 of 22 comparable events produced a positive 5-day return
E5: performance weakened in sideways regimes
```

The final explanation should reference evidence IDs rather than silently synthesizing unrelated observations.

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

HARNS should include narrow deterministic verification for claims that can be checked automatically.

Examples:

- the reported RSI equals the tool output,
- the stated backtest return matches the artifact,
- the evidence ID exists,
- the referenced period is correct,
- a claimed sample size matches the event table,
- an instrument belongs to the expected universe version,
- the backtest used only information known at the time.

The verifier should not attempt to "understand everything".

It should focus on structured claims that can be deterministically checked.

---

## 15. Data Quality Gates

Examples:

- missing required bars,
- duplicated timestamps,
- invalid prices,
- missing publication timestamp,
- unknown corporate-action treatment,
- insufficient sample size,
- unsupported instrument capability,
- inconsistent currency,
- provider warning,
- stale data.

A failed quality gate may produce:

```text
BLOCKED_BY_DATA_QUALITY
```

instead of a fabricated conclusion.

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

These types should not be collapsed into one generic "memory" blob.

---

## 18. Decision Log and Replay

Every completed run should preserve enough information to answer:

> Why did the system reach this conclusion?

The decision/replay record should preserve:

- instrument or universe,
- analysis timestamp,
- `as_of`,
- data versions,
- publication/known timestamps,
- tools called,
- tool versions,
- scenario version,
- technical state,
- fundamental state,
- macro/context state,
- evidence,
- backtest result,
- gate results,
- AI explanation,
- human review.

Completed historical runs should not be silently rewritten.

---

## 19. Human Review

Human review is part of the workflow.

Possible actions:

- accept,
- reject,
- modify,
- ignore,
- request more analysis.

The exact set of actions may evolve.

A human decision must remain separate from a real-world transaction.

The personal execution/broker workflow is intentionally unresolved and tracked in `OPEN_QUESTIONS.md`.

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

ML is not required for the course MVP.

Future ML models may be added behind a stable signal/research interface.

Possible future output:

```text
ModelSignal
  model_id
  model_version
  target
  prediction
  probability_or_score
  feature_set_version
  training_dataset_version
  evaluation_summary
```

An ML output is evidence, not final authority.

The specific framework is unresolved.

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

Important AI-generated outputs should record:

- provider,
- model,
- model configuration where relevant,
- prompt template version,
- structured-output schema version,
- timestamp.

This improves reproducibility and helps explain why two runs may differ.

Sensitive secrets must never be stored in these records.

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

The harness should eventually record:

- run duration,
- state transitions,
- tool calls,
- tool failures,
- provider warnings,
- model calls,
- retries,
- token/cost metadata when available,
- gate outcomes,
- replay identifiers.

Observability is useful for both debugging and future harness experiments.

---

## 28. Course Harness Experiments

The course specification proposes comparing progressively controlled systems such as:

```text
A — Raw LLM
B — LLM + Tools
C — Tools + Stateful Harness
D — C + Evidence + Quality Gate
E — D + Memory + Human Review
```

HARNS should preserve enough instrumentation to compare these configurations without rewriting the entire system.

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

## 29. Initial Scope

The initial implementation should include:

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
