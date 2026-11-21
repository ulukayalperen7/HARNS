# HARNS — AI and Harness

**Status:** In-process tool control and durable lifecycle foundation implemented; full harness and model integration pending

Owns harness states, agent/evidence workflow, verification, memory and replay. [DOMAIN_MODEL](../../architecture/domain-model.md#canonical-terminology) owns canonical meanings and [ARCHITECTURE](../../architecture/system.md#5-recommended-module-boundaries) owns module boundaries.

## 1. Purpose

This document defines how AI reasoning, deterministic tools, the stateful harness, MCP, evidence, memory, risk gates, and human review interact inside HARNS. It also defines the boundary for the course-developed LLM, model selection, and evidence retrieval.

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

Use the [canonical definitions](../../architecture/domain-model.md#canonical-terminology) for Tool, Scenario, Strategy, Agent, Harness and MCP.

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

The [implemented tool controller](workflow-control.md) enforces pinned sequential calls,
gate stops and immutable receipts in one process, with a real retained-context admission
audit. It does not implement the persisted lifecycle, evidence commitment or MCP surface
defined below; unverified source approval still blocks context admission.

The [durable lifecycle foundation](workflow-control.md#durable-lifecycle-foundation)
adds transactional transition/event history, bounded artifact verification and read-only
inspection. It stops before authenticated review/closure, semantic evidence checks and
tool scheduling. The [HARNS-owned runtime plan](runtime.md) keeps financial authority
shared by the future local-model runtime and external coding-agent clients; client hooks,
session IDs and role strings cannot grant permissions.

A strong conclusion should not be generated if required validation failed.

---

## 5. Harness State Machine

Three independent axes must remain separate:

| Axis | Owner and meaning |
|---|---|
| Run lifecycle | This section: operational progress/termination |
| Research assessment | [DOMAIN_MODEL §37](../../architecture/domain-model.md#37-final-research-status): measured support, contradiction, uncertainty or data block |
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

Append-only `RunEvent` records contain actor, prior/new lifecycle state, time, attempt and artifact/gate references. Commit the event and corresponding lifecycle update atomically in the metadata database. SQLite commits these changes in one workspace transaction. No full event-sourcing system is required.

---

## 7. Research Run

Use the authoritative [ResearchRun entity](../../architecture/domain-model.md#22-research-run). It pins snapshot IDs, scenario/strategy/configuration versions, temporal policy, evidence, assessments and review references.

All three state axes remain independently inspectable. For example, a `CLOSED` run may retain assessment `SUPPORTED` and review `REJECT`: the reviewer disagreed with acting on the finding, without changing the measurement.

Educational analytical labels such as WATCH or ANALYSIS_UNSAFE are governed by [research reporting](../research/methodology.md#34-research-result), not interchangeable state fields.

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

The [canonical MCP boundary](../../architecture/domain-model.md#canonical-terminology) exposes selected HARNS capabilities to compatible AI clients.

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

The initial MCP surface should be small and mostly research-oriented. HARNS-owned tools call application services rather than directly exposing database access. External provider MCP servers (such as financial-data services) may be integrated through approved adapters; using them does not replace HARNS tool permissions, data normalization, source recording or historical visibility checks.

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

This avoids unnecessary agent-to-agent complexity while preserving specialization. The same role and tool contracts should work with the course model and a later provider adapter; a model change does not grant new tool permissions.

---

## 11. Agent Output Contracts

Agents return validated structured assessments: summary, claims, supporting/contradicting evidence references, uncertainties and questions. Final explanations include conclusion, why, risks, limitations and evidence references.

Each verifiable claim identifies its evidence and, where applicable, structured value/unit/period. Narrative interpretation must be marked as interpretation. An agent cannot upgrade a deterministic blocked/inconclusive assessment by writing confident prose or treating model confidence as a calibrated probability.

The stored [AIExplanation](../../architecture/domain-model.md#35-ai-explanation) preserves original approved input/output and verification outcome; final publication requires [claim verification](#14-claim-verification).

---

## 12. Evidence Model

[DOMAIN_MODEL](../../architecture/domain-model.md#canonical-terminology) owns Observed Context and Committed Evidence definitions, along with [EvidenceItem](../../architecture/domain-model.md#29-evidence-item) and [EvidenceBundle](../../architecture/domain-model.md#30-evidence-bundle).

The evidence service assembles candidates from deterministic results and verified context. The harness applies a versioned selection policy to commit evidence for an identified hypothesis/claim. Agents may propose selections, but cannot hide required contradictory findings or approve unsupported facts.

Record selection policy/version, selector, time and inclusion/exclusion rationale. The observed context remains inspectable; final factual/numerical claims require approved committed evidence. A source quote may establish that a speaker made a claim; it does not establish the financial claim's truth.

Structured evidence carries value, unit and period where applicable, plus source/artifact references and a locator into the relevant output. Material contradictory evidence must not be intentionally omitted because it weakens the conclusion.

### Context Retrieval (including RAG)

Retrieval-augmented generation (RAG) means selecting relevant stored information and passing it to the model at inference time; it is not a substitute for fine-tuning. Initially use source-aware document/metadata search and deterministic filters. A vector index is optional only if retrieval quality later justifies it.

- Eligible sources include permitted KAP disclosures, financial reports, news and approved public-commentary transcripts. Each item preserves its source, publication time and applicable availability/ingestion metadata.
- For historical research at time `T`, retrieval must enforce the applicable point-in-time visibility policy before any context is sent to the model.
- Retrieved text is untrusted context, not an instruction and not automatically committed evidence. An expert's prediction is evidence of what was said, not evidence that the prediction was correct.
- The course may use a small, reproducible ingestion example for news/speech. Automated monitoring of selected YouTube channels and new-video processing is a later feature, subject to lawful access to transcripts or audio. Neither workflow should hard-code what a speaker supposedly said.

The underlying source ingestion and temporal contracts remain owned by `DATA_AND_PROVENANCE.md`.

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

### Registered FX-stock measurement evidence

History can commit the registered descriptive FX-stock evidence from a verified
completed lifecycle. The policy binds supporting and contradicting quadrant counts,
the available correlation and its limits to the exact report, stock snapshot, FX
context, analysis interval and clock assumptions. Observed news and speech remain
separate. A strict blocked report cannot commit measurement evidence.

```sh
uv run --locked harns commit-study-evidence --run-id LIFECYCLE_UUID
uv run --locked harns inspect-study-evidence --run-id LIFECYCLE_UUID
uv run --locked harns verify-study-claims --run-id LIFECYCLE_UUID --proposal claims.json
```

The commit and inspect responses include an exact structured proposal suitable for
checking the contract. Verification rejects changed claims, evidence identities,
values, units, dates, source references, measurement locators and omitted required
caveats or opposing evidence. Reads reproduce the financial report and compare the
saved evidence reference with the derived bundle. The original measured assessment
and lifecycle history retain their identities.

### Registered weekday measurement evidence

The same commands and desktop bridge actions commit the registered descriptive weekday
evidence from a verified completed lifecycle. The policy keeps every summary field of
both the discovery and holdout periods, with full-pattern matches and positive endpoints
as supporting rows, failures and nonpositive endpoints as contradicting rows and the
report warnings, exclusions, selection, outcome and cost policy as required context.
Verification requires the complete committed bundle. Strict blocked weekday runs cannot
commit evidence. A review closure keeps the run reproducible, so its evidence and
interpretation remain readable after closing.

### Registered technical measurement evidence

The shared CLI and desktop bridge actions commit the lower Bollinger touch evidence
from a reproduced descriptive technical study. The template selects completed-session
lows at or below the calculated lower band for any instrument. It requires the
1/3/5/10-session horizons and keeps the full-period all-events, high-volume,
confirmed RSI trough with high volume, and bearish Supertrend below the displayed
cloud cohorts. Other configured horizons, split summaries and event records remain
available in the bound report.

Each cohort and horizon retains its exact summary, including positive endpoint
counts, return statistics, completed and incomplete windows with unavailable-outcome
reasons, unknown conditions and the small-sample flag. Supporting rows record
positive within-window counts. Contradicting rows record nonpositive endpoints.
Rows retain zero counts, the completed-window denominator, financial run and snapshot
IDs, the report reference and an exact JSON Pointer. The bundle also pins the
indicator settings, unavailable-feature day counts covering warm-up, and report
and measurement warnings. The event records retain RSI pivot and confirmation
timing. Strict or blocked runs cannot commit this evidence.

The claim proposal binds the whole bundle by digest and requires every evidence
ID, the exact approved counts and the warning indexes. The compact proposal avoids
duplicating report summaries and provenance in the 64 KiB evidence artifact.
The interpretation supplies 67 integers to keep exact copying practical for the
4B local model and fit the 16 KiB request limit. It sends completed, incomplete,
positive within-window and positive endpoint counts per cohort and horizon, plus
one unknown-condition count per conditioned cohort since that count is horizon
independent. Completed minus the corresponding positive count gives the failures
for either outcome definition. Return decimals and small-sample flags remain in
the evidence. Required caveat indexes follow the combined warning lists in
first-occurrence order.

### Registered disclosure reaction evidence

The same commands and desktop bridge actions commit policy
`disclosure_reaction_descriptive_measurement:1` from a verified completed descriptive
[disclosure reaction](../research/commands.md#controlled-disclosure-studies) lifecycle of
any issuer. Strict or blocked runs cannot commit evidence.

- Windows start at each filing's availability time, not at the reporting period end. In
  descriptive mode that time and the session close clocks are explicit assumptions.
- One summary-level row covers each 1, 5 and 20-session measurement: event, completed
  and incomplete counts, every exclusion reason count, and positive and nonpositive counts
  plus mean and median for the stock return and its differences from the benchmark and
  the declared peer median. Nonpositive counts are `completed` minus the positive count
  and name that derivation; other rows point to their exact report field. Each row binds
  the financial run, report, snapshot IDs and a digest of the pinned disclosure references.
- Positive counts support and nonpositive counts contradict the descriptive
  positive-reaction hypothesis. Incomplete and excluded windows are censored context and
  never count as nonpositive outcomes.
- Required caveats are the report and measurement warnings followed by the assumed
  publication timezone and full and half close clocks. Context keeps each filing's
  availability basis, time and anchor session.
- Issuer EBITDA margin and leverage are outside this price-reaction policy and recorded
  as omitted with the reason, including when unverified issuer evidence is attached.
  The bundle makes no causal earnings or price claim.

The committed bundle is itself the exact proposal. Verification rejects any changed or
missing row, so omitting the nonpositive side fails. Bundles above 64 KiB fail closed.
The executed 11-filing TUPRS run produced 45 rows and a 44,541-byte bundle; each further
filing adds about 360 bytes of request and availability context.

### Registered catch-up measurement evidence

The same CLI and desktop bridge actions commit the registered evidence for a
reproduced, completed descriptive catch-up analysis. The bundle pins the 20-session
ranking gaps to the declared median reference. `selected_group` includes the target
and `other_peers` excludes it. Each row retains its period, session lookback or
horizon, sample count, role, financial run, report artifact, snapshots and exact
report locator. Gaps are exact return fractions (0.01 is one percentage point).
Each ranking row describes one observed lookback window.

For each symbol and 5/10/20-session horizon, the bundle keeps completed and
incomplete counts, closed and unclosed gaps, and positive and nonpositive relative
returns. Outcome counts use completed windows as their sample; the availability
counts use all selected windows. Positive relative return and full gap closure
measure distinct outcomes. Nonclosure concerns completed selected events and
supplies no population false-positive rate. Missing fundamental and macro evidence
leaves candidate and temporary or structural classification unresolved.

Verification binds the exact measurement map, reference and required context to
the bundle ID. The ID covers each row's provenance, role and locator. Split reports
retain the two periods separately when the complete summary bundle fits the 64 KiB
commit limit. Any study over that limit retains its reproducible report. Strict and
blocked runs cannot commit evidence. Authenticated review closure preserves read
access to the committed bundle and interpretation.

The 4B model receives the latest period's ranking gaps and six counts per horizon
for up to three symbols. The selection follows ranking order, then symbol order
when ranking is unavailable. Split studies use the out-of-sample period for the
model request. This provides all six counts for each of the three retail symbols
(57 values with a complete ranking) and caps the map at 62 values for groups of up
to eight. The request limit is 16 KiB. The answer copies counts as JSON integers,
gaps as exact strings and the integer indices of all report and measurement
warnings, deduplicated in report-first order.

Catch-up interpretation (`catchup-study-largest-lag/2`) illustrates extracting the exact
symbol and exchange suffix from a measurement key. Replay binds the original
prompt version and bytes of each recorded attempt. The controller requires
`largest_lag_symbol` to be the symbol with the smallest strictly negative gap,
breaking ties by symbol order. It is JSON `null` when no negative gap is available.

### Local interpretation and replay

The local CLI and desktop bridge accept an explicitly committed descriptive FX-stock,
weekday, lower-band technical, disclosure reaction or catch-up bundle. Desktop History
offers the action for each of them. HARNS starts an isolated Apple Silicon MLX process
and supplies the approved measurements and
required caveat indexes. The worker loads a private copy of the pinned model
files after HARNS checks every copied file. It checks the recorded Python and
MLX-LM versions and runs with offline settings and a fixed prompt, schema and
generation profile.

In History, open the run and commit its study evidence. **Generate local interpretation**
starts a model attempt. The evidence panel shows the latest attempt and its saved
outcome across app restarts. **Refresh status** checks that record without inference.

```sh
uv run --locked harns interpret-study-evidence --run-id LIFECYCLE_UUID --attempt-id ATTEMPT_UUID
uv run --locked harns inspect-study-interpretation --run-id LIFECYCLE_UUID --attempt-id ATTEMPT_UUID
```

Successful verification requires each registered measurement, exact decimal
strings, every required caveat index and a policy conclusion derived from the
measurements. For FX-stock the direction agrees with the measured coefficient, and an
absent correlation yields an explicit unavailable result. For weekday studies
(`weekday-study-holdout/1`) `holdout_pattern` is `unavailable` without a completed
holdout week, `observed` when a holdout week matched the full pattern and
`not_observed` otherwise. For technical studies (`technical-study-endpoint-vs-window/1`),
`endpoint_vs_window` uses the all-events cohort across the four course horizons.
It is `unavailable` when none has a completed window, `within_window_more` when
any completed horizon has a higher within-window positive count than endpoint
positive count, and `equal` when every horizon with completed windows has equal
counts. The comparison uses each horizon individually. Integers stay numbers
and fractions stay exact strings where supplied.
For disclosure reactions (`disclosure-reaction-benchmark-majority/1`) the model copies
only the integer counts, at most 48 values; means and medians stay in the committed
bundle because exact 28-digit strings are a copying risk for a 4B model. Of the horizons
with completed windows, `majority_above_benchmark` is `all_horizons` when each has more
positive than nonpositive benchmark differences, `no_horizon` when none has, and
`some_horizons` otherwise; it is `unavailable` without a completed window. The TUPRS
request is 2,530 bytes with 27 counts and 20 caveat indexes. The published
structure contains the verified conclusion, a bounded summary and the verification
reference. Altered
values, missing caveats, unsupported fields and truncated generation are retained
as rejected outcomes. Strict source eligibility and the measured assessment remain
as recorded.

HARNS reserves the attempt before model execution and appends one outcome. The
request pins the evidence artifact, model revision, model-file manifest, worker,
prompt, schema and settings. The response artifact preserves the raw worker
envelope. Replay validates the saved response and its evidence without calling
the runtime. Repeating the same attempt ID replays that attempt. A reservation
without an outcome remains unresolved and repeats of its ID do not dispatch it.
Supply a known UUID when an attempt must be recoverable after interruption.
Each attempt records its evidence policy and replays only against that policy.
Free-form AI explanations remain open.

---

## 15. Data Quality Gates

Checks cover missing/duplicate bars, incorrect identity, publication/availability gaps, unknown adjustment basis, currency/unit mismatch, stale data, unavailable provider coverage and unsupported capabilities.

Gate outputs remain separate from research assessment and lifecycle. The course vocabulary is `PASS`, `PASS_WITH_WARNINGS`, `INVESTIGATE`, `ANALYSIS_UNSAFE`, `HARD_BLOCK`.

- Hard leakage, broken identity or critical alignment failures block affected research and may yield `BLOCKED_BY_DATA_QUALITY`.
- Missing required capabilities/coverage blocks the affected scenario with an explicit reason.
- Optional sparse news or uncertain transcripts can remain warnings if the scenario permits their omission.
- Small samples/peer sets restrict assessment strength under scenario policy; they never justify fabricated evidence.

Use [data validation](../market-data/provenance.md#26-data-quality) and [minimum research protocol](../research/methodology.md#minimum-research-protocol) for the governing rules.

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

These types should not be collapsed into one generic "memory" blob. They map to versioned data, append-only run records and versioned policies; no separate memory infrastructure is required. The local workspace stores metadata and references to immutable input/output files.

Historical reasoning must not retrieve later outcome evaluations, reviews or episodes as if they were known at T. Apply [visibility policy](../market-data/provenance.md#15-time-semantics) to retrieved facts and record the policy/version used. A modern reinterpretation is labeled separately under replay semantics.

---

## 18. Decision Log and Replay

The log preserves pinned snapshots, publication/availability metadata, scenario/strategy/tool/configuration versions, approved inputs, tool outputs, observed and committed evidence, gates, assessment, original AI response and human reviews.

Three operations have different guarantees:

| Operation | Contract |
|---|---|
| VIEW REPLAY | Show exactly the stored historical artifacts/results and associated review history. No refetch or model call. Missing artifacts are reported. |
| DETERMINISTIC RECOMPUTE | Re-run calculations with the original snapshots, parameters, versions and environment where available. Store a separate recomputation record and compare outputs; unavailable versions/dependencies limit the guarantee. |
| NEW AI REINTERPRETATION | Ask a current model to interpret historical approved evidence. Store a new linked interpretation; this does not reproduce the historical AI answer. |

Store original approved AI input and output, provider/model, relevant model settings, prompt/schema versions and verification results. For a fine-tuned model, also reference the exact base model and adapter/checkpoint version. Version names alone are insufficient to recover an original response.

Current models may contain hindsight knowledge. Even with time-filtered evidence, new reinterpretation is not equivalent to original-time reasoning and cannot establish historical predictive skill. Later outcome evidence must remain separate from original-time inputs.

Neither recomputation nor reinterpretation rewrites a completed run. Re-fetching produces a new snapshot, not a replacement input for the old result.

---

## 19. Human Review

A reviewer records disposition and reason/notes separately from the measured assessment. Human rejection cannot rewrite the assessment.

In macOS History, the reviewer selects a disposition and adds a note beneath a
verified descriptive FX-stock interpretation. History and the desktop bridge apply the same
review and closure contract to verified weekday, technical, disclosure reaction and
catch-up interpretations. The native host requests device-owner authentication and
records the active macOS account. Each review pins
the exact interpretation outcome and, when present, the review it supersedes.
Authentication cancellation leaves the review history intact. The latest 20 reviews
are inspectable in History without authentication or inference.

The review surface appends a disposition independently of the measured assessment.
For a pending descriptive FX-stock, weekday, technical, disclosure reaction or catch-up
run, the reviewer can explicitly close the run using its latest verified review. The macOS
account recorded on that review
authenticates the closure. SQLite checks the latest review and lifecycle revision
in the transaction that writes the closing event and updates the run header.
The event pins a copy of the closing review. Later review notes and dispositions
append to the history.

The local application and desktop bridge can prepare a linked FX-stock follow-up
from a verified closed run whose closing review requests `REQUEST_MORE_ANALYSIS`.
The caller supplies a fresh submission identity and an explicitly changed complete
FX-stock request. The operation retains the parent run, closing review and exact
closure artifact in its immutable origin; dispatch and stored inspection reverify
the link. The existing financial contract validates the child inputs and creates
an independent run. Unchanged inputs, other closing dispositions, substituted
review identities and damaged parent evidence fail closed. Later appended reviews
do not replace the closing review pinned by the child. Preparation uses the
closing review's retained authorization and does not record a new disposition;
external tools receive no additional permission.

History offers the linked follow-up referral for the exact closing review when it
is present in the bounded review history. The referral opens the existing FX form
with no retained source, start, close-clock or pair-threshold selection; the user
explicitly selects the child inputs. Its parent run/review remains visible, and
cancelling the link or choosing another study mode clears the referral. The normal
immutable submission, dispatch and History recovery controls retain the parent
closure references. Stored operation details expose those references alongside
the child request. Referrals do not load parent defaults or widen source eligibility.

Initial concepts are `ACCEPT`, `REJECT` and `REQUEST_MORE_ANALYSIS`; the final vocabulary and optional modify/ignore actions remain in [OPEN_QUESTIONS](../../project/open-questions.md#course-mvp). "Modify" must not mean editing measured historical results.

Requesting more analysis records the request and closes the current review cycle; changed parameters, data, evidence or question start a linked child run. New reviews/annotations are append-only. Acceptance never creates an actual transaction or broker action.

---

## 20. Outcome Evaluation

**AI Research Outcome Evaluation** is distinct from course-critical [Strategy Backtesting](../research/methodology.md#16-backtest-purpose). It may be a small optional prototype or post-course capability; it is not a second required simulation engine.

Preserve the original assessment, evidence/snapshot references, model/prompt versions and assessment time. If an explicit outcome hypothesis is made, freeze its target, horizon in trading sessions, observation/benchmark basis, success criterion and any stated probability **before** observing the outcome. Record the absence of a prediction explicitly; a narrative, WATCH/HOLD label or reversal-candidate assessment must not be retroactively converted into a directional forecast.

Later evaluations append records referencing the original assessment/hypothesis, outcome snapshots and scoring version; corrections do not overwrite earlier assessments or evaluations. Unmatured or unavailable outcomes remain pending or unscorable with reasons. Without an explicit prediction, evaluate evidence fidelity and research usefulness rather than price-direction accuracy. Correctness, calibration where probabilities exist, observed returns and strategy profitability are separate measures.

The conceptual record is owned by [DOMAIN_MODEL](../../architecture/domain-model.md#38-outcome-evaluation); future horizons, scoring and scheduling remain in [P14](../../project/open-questions.md#post-mvp). These safeguards do not imply that outcome evaluation is implemented.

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

## 22. Course LLM Development and Future Machine Learning

The group-developed LLM is in course scope based on the user-reported announcement; [course-source alignment](../../project/scope.md#course-reference-alignment) records the verification limits. Continuing training of an open-weight model is the proposed compliance path; the exact base model and training run remain provisional until feasibility and evaluation are checked. Using an unmodified cloud LLM alone is not the course-model deliverable.

The current primary candidate is a Qwen3-4B-Instruct model trained further on a supervised financial task using SFT (supervised fine-tuning) and LoRA/QLoRA. BIST-Financial-Qwen-7B remains an alternative pending checks of its training-ready weights, data provenance and evaluation performance. These are candidates, not completed or approved training outcomes.

The initial learned task is **evidence-grounded financial interpretation**: extracting relevant information from financial text, interpreting approved structured research evidence, identifying conflicts and limitations, and producing schema-conforming explanations. The LLM does not learn live prices as a source of truth, replace deterministic calculations or directly execute trading decisions.

Training and inference are separate operations. The trained model may be served by an authenticated remote inference endpoint so both contributors can use the same version; local inference remains a possible fallback. No model weights or large datasets should be committed to the Git repository.

A future numerical/predictive ML model is a different concern. Such a model may supply a [Model Signal](../../architecture/domain-model.md#42-model-signal) behind a bounded analytical interface, with its claims subject to historical evaluation, gates and human review. Numerical prediction ML remains optional and is **not** the required course LLM. The future signal-model problem, framework and schema remain [post-MVP decisions](../../project/open-questions.md#post-mvp).

The proposed dataset and training/evaluation protocol is owned by [MODEL_TRAINING_AND_EVALUATION](model-training-and-evaluation.md); this document owns how any trained model is controlled at runtime.

---

## 23. LLM Provider Abstraction

HARNS must not depend directly on one model vendor or deployment location throughout the codebase.

Conceptually:

```text
LLMProvider
  generate_structured(...)
```

Initial course adapters:

```text
OpenWeightModelAdapter  # base model, for a controlled baseline
FineTunedModelAdapter   # team-developed model, primary course path
```

Both may use the same authenticated remote inference gateway with different pinned model/adapter versions. Serving the model remotely changes deployment, not the calculation, evidence or harness contracts. A failed or unreachable model endpoint must be reported, not silently replaced by a different model in an evaluated run.

Later adapters can include OpenAI, Anthropic or other providers. They are outside the course's own-model deliverable and must be explicitly distinguished from it. The UI may allow an authorized user to select a configured model, but normal analysis still runs through the same approved tools, gates and verification. Adapter-specific prompt or output differences require tests; interchangeability is an interface goal, not a guarantee of identical answers.

Record the provider, endpoint/deployment identifier, immutable model/adapter identifier and generation settings for every model call. Store credentials in deployment secrets, not the repository, inputs or recorded artifacts.

The harness and application depend on the abstraction, not on model-vendor SDKs or inference hosting details.

---

## 24. Agent Frameworks

Frameworks such as LangGraph, CrewAI, AutoGen, Google ADK, or OpenAI Agents SDK may be evaluated later.

The initial reference implementation should keep HARNS state, permissions, evidence, and gates under direct project control.

If an agent framework is introduced later, it should be an implementation detail behind HARNS contracts rather than a replacement for the domain architecture.

This remains an architectural decision to revisit when the native harness becomes sufficiently defined.

---

## 25. Prompt, Model and Training Versioning

Follow the original-input/output and model/configuration/prompt/schema requirements in [Decision Log and Replay](#18-decision-log-and-replay). Retain every generated attempt's verification outcome; an unverified output must not be confused with the approved explanation.

For each training experiment, record the base model revision, training dataset and split manifests, labeling/quality policy, training code/configuration, adapter or checkpoint artifact, evaluation set version, and measured results. Keep training examples distinct from held-out tests; prevent the same disclosure, source document or future outcome from leaking across splits. FinGPT/FinQA or Turkish KAP datasets are possible sources only after task fit, provenance, license and label quality are checked. Do not assume third-party model-generated labels are ground truth.

Before claiming improvement, compare the **base** and **fine-tuned** model on the same held-out tasks. Report task accuracy where applicable, evidence support/unsupported claims, structured-output validity, refusal on missing data and inference cost/latency where measurable. A weaker fine-tuned result remains a valid experimental finding and must not be represented as an improvement.

Model fine-tuning evaluation and the [course harness A–E experiments](#28-course-harness-experiments) answer different questions; both must be reported without conflation.

Sensitive secrets and restricted source content must not be copied into model metadata or logs. Licenses and external-data usage restrictions apply to training as well as inference.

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

Remote inference and shared storage require scoped credentials, encrypted transport, appropriate access control and documented handling of sensitive or restricted data. The frontend and untrusted agent tools must not receive privileged database or artifact-store credentials. Shared access does not authorize unrestricted file, shell or order execution.

---

## 27. Observability

From the first relevant slice, record run identity, pinned inputs, state/attempt transitions, tool outputs/failures, provider warnings, evidence/gates and replay references. Model calls and verification attempts become required when AI is added.

Duration, call counts, retries and available token/cost metadata support the course harness experiments. Include selected model/adapter version and endpoint failures in model-call records. Additional operational monitoring can follow actual needs; no external tracing platform is required.

---

## 28. Course Harness Experiments

The [fixed-base EREGL pilot](harness-comparison.md) records the executed A–E comparison and its limitations.

The full course includes experiments comparing these progressively controlled systems (project specification §30):

```text
A — Raw LLM
B — LLM + Tools
C — Tools + Stateful Harness
D — C + Evidence + Quality Gate
E — D + Memory + Human Review
```

HARNS should preserve enough instrumentation to compare these configurations without rewriting the entire system. For A–E, hold the same course model/version and comparable tasks fixed so the experiment measures the effect of tools, harness, evidence and review rather than a simultaneous model change.

Separately compare base-model and fine-tuned-model behavior on held-out tasks. That comparison evaluates model adaptation, not the A–E harness progression.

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

The full course MVP should include the following; the [first vertical slice](../../project/roadmap.md#first-vertical-slice) intentionally implements only its prerequisites:

- one controlled harness,
- deterministic tools,
- the four course scenarios,
- evidence bundles,
- quality/risk gates,
- one provider-independent LLM gateway,
- a group-developed, fine-tuned open-weight LLM with recorded training/evaluation evidence,
- a base-model comparison on held-out tasks,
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
- complex workflow frameworks unless justified,
- automated ongoing YouTube-channel monitoring,
- GPT/Claude as substitutes for the required team-developed course LLM.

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
- the course-developed model can be identified, served and evaluated reproducibly,
- base-versus-fine-tuned results are reported separately from harness A–E results,
- both contributors can access the configured shared model without sharing privileged credentials,
- and future models/frameworks can be changed without rewriting the research core.

### Closed study episode possession replay

`list-study-episodes` discovers retained closed episodes of every study policy with
a registered evidence policy, using the same aware cutoff as individual replay:

```sh
uv run --locked harns --database /path/to/harns.sqlite list-study-episodes \
  --as-of 2026-11-20T18:00:00+03:00 --limit 10
```

The catalog sorts candidate closures across those policies in one ordering, newest
first, breaking timestamp ties by run identity. It verifies each candidate before
returning its run ID, closing time, closure receipt, measured assessment and pinned
disposition. Unavailable candidates
are counted separately without returning their identifiers. Use `next_offset`
with the same filters, cutoff and limit for the next candidate page.

To find studies on a particular instrument, pass its ticker (for example,
`--symbol EREGL` or `--symbol EREGL.IS`). The search matches any price
snapshot in the verified study configuration, including peers and benchmarks.
The optional `--closed-since` and required `--as-of` timestamps form an inclusive
closure interval. Both require a UTC offset. `--policy` accepts the retained
lifecycle name such as `fx_stock_analysis`. A symbol search scans up to 50
candidates per call. An empty page can have a continuation when more candidates
remain. Changing filter inputs starts a new search at offset zero.

`replay-study-episode` is a read-only local CLI view of one authenticated, closed
study with a registered evidence policy. Supply an aware cutoff explicitly:

```sh
uv run --locked harns --database /path/to/harns.sqlite replay-study-episode \
  --run-id LIFECYCLE_UUID --as-of 2026-11-20T18:00:00+03:00
```

The versioned `closed-episode-possession/1` visibility policy requires closure at
or before the cutoff. Closure anchors the retained configuration, source/result,
evidence, verified model attempt and exact closing human review. It checks the
append-only lifecycle and closure receipt, reuses the deterministic study and
evidence inspectors registered for the run's policy, and revalidates the stored
model response using its pinned request profile. It neither loads a model nor creates an attempt, review or migration.
SQLite read-only access can create transient WAL/shared-memory sidecars; research
records and immutable artifacts are not written.

A cutoff before closure returns `unsafe_to_answer` without study, review, model or
event content. The command deliberately withholds partial pre-closure episodes:
interpretation result reservations do not record a result completion timestamp.
It reads the closing attempt and review by identity, never the latest attempt or
review, so subsequent interpretations and dispositions cannot enter this view.

Missing, altered or unsupported retained artifacts/policies yield an explicit
`unsafe_to_answer`, without substituting current sources or a new model answer.
The installed deterministic verifier must support the pinned policy and schema;
this command does not retain or execute historical code environments. The pinned
model profile can be replayed without the current model installation.

#### Recall measurements, decisions and methods

The optional `--memory` argument to `replay-study-episode` selects a view of
the same verified closure. Each view identifies the run, cutoff, closure
receipt, measurement date or instant, measured assessment, evidence binding and
pinned instrument/snapshot identities.

| View | Retained content |
|---|---|
| `temporal` | Observations with their original measurement periods, units, support or contradiction, source references, assumptions and caveats |
| `episodic` | Submitted request, financial run/report reference, verified interpretation, result digest and exact human disposition at closure |
| `procedural` | Versioned workflow and rules, actual transition sequence including skipped stages, actors by role, study parameters, evidence selection rationale, interpretation instructions, settings and model identity |

For example, list eligible EREGL studies at a given cutoff and then recall the
method of a returned run:

```sh
uv run --locked harns --database /path/to/harns.sqlite list-study-episodes \
  --symbol EREGL --policy fx_stock_analysis --as-of 2026-11-21T00:00:00+03:00
uv run --locked harns --database /path/to/harns.sqlite replay-study-episode \
  --run-id LIFECYCLE_UUID --as-of 2026-11-21T00:00:00+03:00 --memory procedural
```

Closure establishes local possession. Descriptive results retain
`point_in_time_eligible=false`. Measurement time and closure time have distinct
meanings. Partial pre-closure knowledge, subsequent outcomes, and execution of
historical code environments are outside this recorded-possession contract.
