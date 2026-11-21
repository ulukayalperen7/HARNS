# HARNS — Domain Model

**Status:** Instrument/universe and daily price contracts implemented; remaining entities are conceptual

Owns canonical terminology and conceptual entities. Wire/data contracts belong to [DATA_AND_PROVENANCE](../domains/market-data/provenance.md); control behavior belongs to [AI_AND_HARNESS](../domains/harness/ai-policy.md).

## 1. Purpose

This document defines the major business/domain concepts in HARNS and the boundaries between them.

The goal is to keep the financial research core independent from specific providers, databases, UI frameworks, LLM vendors, and markets.

This document describes conceptual models. Exact Python classes and database tables may differ. The SQLite workspace and private artifact directory implement these concepts without changing their identities.

---

## Canonical Terminology

These definitions are authoritative throughout HARNS.

| Term | Definition |
|---|---|
| Scenario | A structured financial research question. |
| Strategy | An explicit reusable set of trading/decision rules including entry, exit and risk behavior where applicable. |
| Event Study | Historical measurement of what happened after defined events. |
| Backtest | Historical simulation/evaluation of an explicit strategy/rule set under stated assumptions. |
| Provider | Acquires external financial or context data and maps it into canonical contracts, using the acquisition/normalization boundary. An LLM inference adapter is a separate dependency. |
| Tool | A bounded deterministic retrieval/calculation/application operation. Live acquisition is versioned on capture; repeated external calls are not promised identical data. |
| Agent | A reasoning/interpretation role over approved structured inputs. |
| Harness | The workflow/state/permission/gate/control layer. |
| MCP | An external protocol adapter exposing approved HARNS capabilities. |
| Observed Context | Everything relevant the system inspected for the run. |
| Committed Evidence | Explicit evidence selected for the final research assessment, including material contradictions. |
| ResearchRun | The auditable record of one research execution, with pinned inputs and separately recorded assessment and human review. |
| HumanDecision / HumanReview | HumanDecision is the general concept; HumanReview records disposition of a research result. Acceptance does not imply investment intent or a transaction. |
| ExecutionRecord | A future record of an actual transaction. Tool execution and simulated fills are separate concepts. |

The entity sections below refine identity and relationships; they do not select Python classes or database tables.

## 2. Domain Principles

1. Use internal stable identities.
2. Separate research from execution.
3. Separate raw observations from interpretations.
4. Separate scenarios from strategies.
5. Preserve time and provenance.
6. Version anything that changes analytical meaning.
7. Avoid stock-specific domain types where a multi-asset concept is more appropriate.
8. Represent missing capabilities explicitly.
9. Preserve historical research records.
10. Make evidence addressable by ID.

---

## 3. Instrument

An `Instrument` is a venue-specific research/tradable listing or pair represented by a stable internal HARNS `instrument_id`.

Conceptual identity includes a display symbol, venue, asset class/type, optional issuer, quote currency/asset, and base currency/asset where relevant. Market/timezone policy and active interval are references, not provider identifiers.

Examples: THYAO on BIST; NVDA on NASDAQ; BTC/USDT on Binance. The same economic asset on another venue is a distinct listing/pair identity. An issuer or underlying asset may link related instruments later without a universal inheritance hierarchy.

Provider symbols are effective-dated aliases. A symbol change alone does not change the stable ID; a merger/replacement must not be assumed to preserve identity. Mapping and ambiguity rules are owned by [data policy](../domains/market-data/provenance.md#6-canonical-instrument-identity).

Phase 2 implements immutable `Instrument`, `InstrumentSpec`, `Issuer` and `SymbolAlias` values with `InstrumentRegistry` operations. An instrument record includes its stable UUID and an append-only revision number. Registry state is in memory; these Python types do not prescribe database tables or wire formats. See [implemented identity operations](../domains/market-data/provenance.md#implemented-identity-operations).

---

## 4. Asset Class

Possible values may eventually include:

```text
EQUITY
CRYPTO
FX
COMMODITY
ETF
FUND
INDEX
```

The course MVP initially focuses on BIST equities and market/index benchmarks.

---

## 5. Issuer

An `Issuer` represents the economic/legal entity behind an instrument where relevant.

Conceptual fields:

```text
Issuer
  issuer_id
  legal_name
  country
  website?
  description?
```

This distinction matters because one issuer may have multiple instruments.

Crypto or some other assets may not have a conventional issuer.

---

## 6. Venue

A `Venue` represents the market/exchange where an instrument trades.

Examples:

```text
BIST
NASDAQ
NYSE
BINANCE
```

Conceptual fields:

```text
Venue
  venue_id
  name
  country?
  timezone
  calendar_id
```

---

## 7. Currency

Currency should be explicit.

Examples:

```text
TRY
USD
EUR
USDT
```

This becomes important for:

- portfolio valuation,
- cross-market comparison,
- macro exposure,
- multi-currency returns.

---

## 8. Provider Symbol Mapping

A `ProviderSymbol` maps an instrument to a provider alias over an effective interval, with source/availability metadata. The [mapping contract](../domains/market-data/provenance.md#6-canonical-instrument-identity) owns uniqueness and temporal resolution. A provider alias such as `THYAO.IS` is not a HARNS ID.

---

## 9. Universe

A `Universe` is a named versioned group of instruments used in research. Membership belongs to an exact universe version and records effective intervals; historical index membership also needs availability/provenance.

Examples include the frozen course cohort, changing BIST 100/BIST 30 constituents, future-market universes and personal watchlists. These are configurable selection policies, not stock-specific behavior in generic calculations. The [universe policy](../domains/market-data/provenance.md#8-universe) owns the instructor list, sector map, versioning and survivorship limitations.

Phase 2 implements a stable `Universe` UUID with `SYSTEM` or `CUSTOM` kind, immutable full-set `MembershipRevision` records and `FrozenUniverse` research selections. System updates use a dedicated validated synchronization operation; ordinary custom-list edits cannot alter or archive system lists. Custom lists support renaming, membership replacement and archiving. Archive preserves history and existing snapshots. This is domain protection, not authentication or user ownership. See [effective-date and correction semantics](../domains/market-data/provenance.md#implemented-universe-operations).

---

## 10. Classification

A `Classification` assigns an instrument to a named taxonomy/version and sector/industry over an effective interval. The [data policy](../domains/market-data/provenance.md#9-classification) owns source, availability and course-map rules. Classification is input data, not a condition hard-coded into financial formulas.

---

## 11. Market Profile

A `MarketProfile` captures market-specific behavior.

Examples:

- session rules,
- timezone,
- trading calendar,
- settlement conventions,
- minimum quantity rules,
- 24/7 trading,
- supported data types.

Conceptual:

```text
MarketProfile
  market
  calendar
  timezone
  capabilities
  policy_version
```

---

## 12. Capability and Coverage

A capability states what an instrument/market conceptually supports: price history, corporate fundamentals, disclosures, dividends or sector classification, for example. Session behavior such as 24/7 trading belongs to the market profile.

Provider coverage states whether configured sources supply usable data for a particular instrument, interval, period and schema/basis.

An equity may support fundamentals while its configured provider lacks historical filings. Return a coverage failure, not "equities do not support fundamentals." Scenarios declare conceptual capabilities and independently check actual input coverage.

---

## 13. Price Bar

A canonical OHLCV observation for a listing/pair and interval. The authoritative fields, uniqueness, timezone/session and adjustment semantics are in [Canonical Market Bar](../domains/market-data/provenance.md#10-canonical-market-bar).

---

## 14. Corporate Action

An instrument-linked event that can change prices, share quantities or identity, with effective/ex/payment dates as applicable, source and availability/revision metadata. Supported treatment and exclusions are owned by [Corporate Actions and Return Policy](../domains/market-data/provenance.md#11-corporate-actions-and-return-policy).

---

## 15. Fundamental Fact

A sourced financial observation about an issuer or an instrument-specific metric, with period, accounting basis and revision identity. See the [fundamental data contract](../domains/market-data/provenance.md#12-fundamental-data).

---

## 16. Macro Observation

A sourced value for a macro series/observation period and release revision. See [Macro Data](../domains/market-data/provenance.md#13-macro-data) and [Time Semantics](../domains/market-data/provenance.md#15-time-semantics).

---

## 17. Context Item

A timestamped disclosure, news, transcript or commentary item linked to its original source and related instruments. See the [context contract](../domains/market-data/provenance.md#14-context-item).

A retrieved passage used in retrieval-augmented generation (RAG) remains linked to its underlying `ContextItem`, permitted source artifact and time/availability metadata. Retrieval does not turn commentary into verified market facts or create a second authoritative document store. Automated channel monitoring and transcript acquisition are ingestion workflows, not new instrument or financial fact types.

---

## 18. Source Reference

A `SourceReference` connects a domain fact to its origin.

Conceptual:

```text
SourceReference
  source_ref_id
  provider_id
  external_id?
  uri?
  retrieved_at
  raw_artifact_id?
  content_hash?
```

---

## 19. Raw Artifact

An immutable original artifact or accurately labeled source capture. See [capture policy](../domains/market-data/provenance.md#17-raw-artifacts-and-source-capture); a normalized export must not masquerade as original content.

---

## 20. Dataset Snapshot

A published immutable analytical input identified by `snapshot_id`, distinct from its logical `dataset_id`. Runs reference exact snapshot IDs. A retained ID resolves to the same published artifact versions. The publication protocol belongs to [data policy](../domains/market-data/provenance.md#24-dataset-snapshot-and-manifest), not to the domain entity.

---

## 21. Research Question

Conceptual:

```text
ResearchQuestion
  question_id
  natural_language_text
  target_instruments_or_universe
  as_of
  requested_scenario?
```

---

## 22. Research Run

A `ResearchRun` is the main auditable analysis object.

Conceptual:

```text
ResearchRun
  run_id
  question_id
  scenario_id
  target
  as_of
  created_at
  lifecycle_state
  snapshot_ids
  visibility_policy_version
  universe_version
  classification_version
  parameters
  market_policy_version
  tool_versions
  scenario_version
  strategy_version?
  evidence_bundle_id?
  historical_evaluation_refs
  AI_explanation_id?
  human_review_ids
  research_assessment?
  parent_run_id?
```

A `ResearchRun` records a single research execution regardless of which contributor starts or reviews it. Access rights and concurrent persistence are enforced at application/storage boundaries; completed run measurements are not rewritten when a different model later reinterprets the evidence. Model-specific generation details belong to the linked `AIExplanation`, not to the scenario or instrument.

---

## 23. Scenario Definition

A `ScenarioDefinition` supplies the versioned inputs and evaluation configuration for a Scenario from the [canonical terminology](#canonical-terminology).

Conceptual:

```text
ScenarioDefinition
  scenario_id
  name
  version
  required_capabilities
  required_inputs
  parameters_schema
  evaluation_method
```

Course scenarios:

- Sector Relative-Value / Catch-Up
- Weekday and Multi-Day Pattern
- Technical Reversal Event
- Quarterly Fundamental Change and Price Reaction

---

## 24. Scenario Result

Conceptual:

```text
ScenarioResult
  run_id
  scenario_id
  metrics
  historical_events
  evidence_candidates
  warnings
  status
```

A scenario result is not an AI explanation.

---

## 25. Strategy Definition

A `StrategyDefinition` supplies the versioned rule contract for a Strategy from the [canonical terminology](#canonical-terminology).

Conceptual:

```text
StrategyDefinition
  strategy_id
  name
  version
  compatible_capabilities
  input_data
  signal_rules
  filters
  entry_rule
  initial_stop_rule
  trade_management_rule
  exit_rule
  parameters
```

Strategies must be reusable across compatible instruments.

---

## 26. Strategy Variant

A variant represents one configuration/version of a strategy.

Conceptual:

```text
StrategyVariant
  variant_id
  strategy_id
  strategy_version
  parameters
  version
  created_at
  rationale
```

This prevents silent parameter mutation.

---

## Historical Evaluation Record

Event studies and strategy backtests both preserve an evaluation ID/type, run/question reference, rule/parameter version, snapshot IDs, decision period, outcome coverage/horizons, benchmark/basis, eligibility/exclusion counts and result artifact references.

An event study does not require a `strategy_variant_id` or simulated trades. Strategy BacktestRequest/Result below specialize this record. [Research policy](../domains/research/methodology.md#minimum-research-protocol) owns calculation and statistical semantics.

## 27. Backtest Request

Conceptual:

```text
BacktestRequest
  backtest_id
  strategy_variant_id
  target_universe
  period
  benchmark
  cost_model
  market_policy_version
  snapshot_ids
```

---

## 28. Backtest Result

Conceptual:

```text
BacktestResult
  backtest_id
  status
  cumulative_return
  benchmark_return
  benchmark_difference
  max_drawdown
  sharpe?
  win_rate?
  trade_count
  cost_adjusted_result
  out_of_sample_metrics?
  warnings
  artifact_refs
```

A backtest result does not prove future profitability.

---

## 29. Evidence Item

An `EvidenceItem` links an inspectable observation to the hypothesis or claim it supports or contradicts.

Conceptual fields:

```text
EvidenceItem
  evidence_id
  run_id
  hypothesis_or_claim_id
  role (supporting / contradicting)
  statement
  structured_value?
  unit?
  period?
  source_refs
  artifact_refs
  artifact_locator?
  quality?
```

Where a value exists, preserve its unit and period as applicable. Links must resolve to stored inputs/results. Confidence in a source is not a calibrated probability that a strategy succeeds. [Evidence workflow](../domains/harness/ai-policy.md#12-evidence-model) owns selection and approval.

---

## 30. Evidence Bundle

```text
EvidenceBundle
  evidence_bundle_id
  run_id
  observed_context_refs
  committed_evidence_ids
  selection_policy_id
  selection_policy_version
  selected_by
  selected_at
  selection_reasons
  warnings
```

Committed evidence includes supporting and material contradicting items; contradiction is a role on the linked claim, not a separate hidden collection. Factual/numerical claims in final AI explanations must reference approved evidence. See [verification](../domains/harness/ai-policy.md#14-claim-verification).

---

## 31. Gate Result

Conceptual:

```text
GateResult
  gate_id
  run_id
  gate_type
  status
  reasons
  checked_at
```

Examples:

- data quality,
- leakage,
- sample size,
- capability,
- risk,
- evidence sufficiency.

---

## 32. Run Lifecycle State

`ResearchRun.lifecycle_state` tracks workflow progress only. [AI_AND_HARNESS](../domains/harness/ai-policy.md#5-harness-state-machine) owns the state vocabulary and transition behavior.

It is independent of [research assessment](#37-final-research-status) and [human review](#36-human-review). A human rejection does not change measured research findings.

---

## 33. Run Event

State transitions should be auditable.

Conceptual:

```text
RunEvent
  event_id
  run_id
  event_type
  previous_state
  new_state
  actor
  timestamp
  payload
  attempt_id?
```

This provides an audit trail without requiring full event sourcing.

---

## 34. Agent Assessment

A specialized reasoning role may produce a structured assessment.

Examples:

```text
MarketAssessment
FundamentalAssessment
ContextAssessment
RiskAssessment
```

Common conceptual fields:

```text
summary
supporting_evidence_ids
contradicting_evidence_ids
uncertainties
questions
```

---

## 35. AI Explanation

Conceptual:

```text
AIExplanation
  explanation_id
  run_id
  conclusion
  why
  risks
  limitations
  evidence_ids
  model_provider
  model_name
  model_revision
  adapter_or_checkpoint_ref?
  prompt_version
  schema_version
  model_configuration
  approved_input_artifact_ref
  original_output_artifact_ref
  verification_result_ref
  created_at
```

The model revision identifies the exact base-model or served model version; `adapter_or_checkpoint_ref` identifies a fine-tuned adapter/checkpoint when applicable. A base-model comparison can leave the latter empty. These are **research provenance references**, not model weights, hosting URLs or secrets embedded in the domain. Capture the actual approved prompt input/output and model configuration for view replay; a new model invocation is a separately labeled reinterpretation. [MODEL_TRAINING_AND_EVALUATION](../domains/harness/model-training-and-evaluation.md) owns training/evaluation; [AI_AND_HARNESS](../domains/harness/ai-policy.md#23-llm-provider-abstraction) owns runtime invocation.

---

## 36. Human Review

A `HumanReview` records review ID, run ID, reviewer, disposition, reason/notes and review time. Reviews are append-only; subsequent reviews may supersede earlier dispositions by reference without rewriting history.

Initial concepts include `ACCEPT`, `REJECT` and `REQUEST_MORE_ANALYSIS`; final vocabulary and optional modify/ignore actions remain a [course-MVP decision](../project/open-questions.md#course-mvp). Requests for changed analysis create linked runs under [harness policy](../domains/harness/ai-policy.md#19-human-review).

Research assessment, personal investment intent and actual transactions remain distinct. No transaction is inferred from review.

---

## 37. Final Research Status

The authoritative research-assessment values are:

```text
SUPPORTED
WEAKLY_SUPPORTED
CONTRADICTED
INCONCLUSIVE
BLOCKED_BY_DATA_QUALITY
```

These evaluate evidence against the question; they are not lifecycle states, gate outputs, review dispositions or trading actions. The field may be absent until an assessment exists. A technical failure must not be relabeled as a financial contradiction.

Scenario-specific criteria govern strength; see [research protocol](../domains/research/methodology.md#minimum-research-protocol).

---

## 38. Outcome Evaluation

A later evaluation of a completed research assessment, distinct from a strategy backtest. This is an optional/post-course capability, not an implemented workflow. Conceptual fields:

```text
OutcomeEvaluation
  outcome_id
  run_id
  assessment_ref
  explicit_hypothesis_ref?
  evaluation_horizon
  evaluated_at
  outcome_snapshot_refs
  scoring_version
  instrument_return?
  benchmark_return?
  maximum_drawdown?
  scenario_specific_metrics
  outcome_label?
  notes?
```

It must not overwrite the original run or prior evaluations. Preserve original assessments and any explicit hypotheses before outcomes are observed; an absent prediction remains absent. [Outcome policy](../domains/harness/ai-policy.md#20-outcome-evaluation) owns freezing, eligibility and scoring semantics. These concepts do not require a separate service or a table per concept.

---

## 39. Human Decision vs Execution

Research results, human review/intent and actual transactions are separate records. Accepting a report does not establish a trade.

Future transaction import/synchronization belongs to a separate portfolio/account context, may link actual transactions to research or decisions, and must not become a prerequisite of research. The transaction schema and workflow are deliberately deferred.

---

## 40. Portfolio

Future portfolio/accounting owns holdings, cash, cost basis, valuation, exposure and performance. Its state must remain separate from historical research and simulated positions. No portfolio schema is required for the course.

---

## 41. Alert

A future notification may reference a validated research run or a declared factual trigger. It must not bypass the controls required for its claim. Trigger/channel schemas are deferred.

---

## 42. Model Signal

A future **numerical/predictive ML signal** is versioned analytical evidence, not authority. It will identify its target, feature/training dataset versions, model version and evaluation context. Its exact schema/framework is deferred; the existing evidence/evaluation/harness boundaries remain mandatory.

This optional signal is **not** the group-developed generative financial LLM required for the course. The fine-tuned LLM interprets approved evidence under the harness; it does not become a `ModelSignal` simply because training occurred. Model training experiments and dataset splits are tracked for reproducibility outside market-data snapshots; see [AI and Harness](../domains/harness/ai-policy.md#22-course-llm-development-and-future-machine-learning).

---

## 43. Versioned Concepts

At minimum, the following should be versionable when they affect results:

- dataset schema,
- dataset snapshot,
- universe,
- classification,
- scenario,
- strategy,
- tool/calculation,
- market policy,
- prompt and AI output schema,
- LLM base-model revision, trained checkpoint/adapter and generation configuration,
- model-training dataset/split and held-out evaluation manifests,
- future predictive ML model,
- feature set.

---

## 44. Aggregate Boundaries

Likely aggregate/reference boundaries:

### Instrument / Market Reference Data

Owns:

- identity,
- provider mappings,
- classification,
- capabilities.

### Research Run

Owns:

- question,
- state,
- scenario result,
- evidence references,
- gate results,
- AI explanation reference and verification result,
- append-only human-review references.

### Backtest

Owns:

- historical simulation request,
- strategy version,
- result,
- artifacts.

### Dataset

Owns:

- snapshot,
- manifest,
- source provenance.

Future portfolio/execution should be a separate bounded context.

---

## 45. Design Rule

When adding a new concept, ask:

> Is this a domain concept, an application workflow concept, or an infrastructure detail?

Do not model infrastructure details as financial domain objects unless they truly belong there.

---

## 46. Success Criteria

The domain model is successful if:

- a new BIST stock uses existing generic models,
- future NVDA/BTC/gold support does not require replacing the core model,
- research, human decision, and execution remain distinct,
- historical runs are reproducible,
- evidence is addressable,
- point-in-time information is representable,
- infrastructure/vendor details do not leak into core concepts,
- both collaborators can resolve the same immutable run and snapshot references,
- and base/fine-tuned LLM provenance can be distinguished without making model hosting a financial domain concern.
