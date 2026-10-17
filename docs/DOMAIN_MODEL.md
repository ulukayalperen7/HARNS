# HARNS — Domain Model

**Status:** Draft

## 1. Purpose

This document defines the major business/domain concepts in HARNS and the boundaries between them.

The goal is to keep the financial research core independent from specific providers, databases, UI frameworks, LLM vendors, and markets.

This document describes conceptual models. Exact Python classes and database tables may differ.

---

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

An `Instrument` is the primary tradable/researchable asset identity.

Conceptual fields:

```text
Instrument
  instrument_id
  symbol
  issuer_id?
  venue
  market
  asset_class
  instrument_type
  quote_currency
  timezone
  active_from?
  active_to?
```

Examples:

```text
THYAO
NVDA
BTCUSDT
XAUUSD
```

Provider-specific symbols are mappings, not the primary identity.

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

Different providers may identify the same instrument differently.

Conceptual model:

```text
ProviderSymbol
  instrument_id
  provider_id
  provider_symbol
  effective_from?
  effective_to?
```

Example:

```text
THYAO
  yahoo -> THYAO.IS
```

---

## 9. Universe

A `Universe` is a named versioned group of instruments used in research.

Examples:

- BIST 100 at a specific date,
- BIST banking peer group,
- custom 30-stock course universe,
- S&P 500 at a specific date,
- personal watchlist.

Conceptual model:

```text
Universe
  universe_id
  name
  version
  effective_from
  effective_to?
  source
```

Membership is separate:

```text
UniverseMembership
  universe_id
  instrument_id
  effective_from
  effective_to?
```

---

## 10. Classification

Classification describes sector/industry membership.

Conceptual model:

```text
Classification
  instrument_id
  taxonomy
  sector
  industry?
  effective_from
  effective_to?
  source
```

The course may initially use simplified sector labels.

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

## 12. Capability

Capabilities prevent invalid cross-asset assumptions.

Examples:

```text
PRICE_HISTORY
FUNDAMENTALS
DISCLOSURES
DIVIDENDS
SECTOR_CLASSIFICATION
ORDER_BOOK
FUNDING_RATE
24_7_TRADING
```

A scenario should declare required capabilities.

---

## 13. Price Bar

Canonical OHLCV representation:

```text
PriceBar
  instrument_id
  timestamp
  interval
  open
  high
  low
  close
  volume
  currency
  adjustment_basis
  source_ref
```

---

## 14. Corporate Action

Conceptual model:

```text
CorporateAction
  action_id
  instrument_id
  action_type
  event_date
  ex_date?
  payment_date?
  ratio_or_amount?
  currency?
  source_ref
```

Potential types:

- dividend,
- split,
- rights issue,
- bonus issue,
- merger,
- symbol change.

---

## 15. Fundamental Fact

Conceptual model:

```text
FundamentalFact
  fact_id
  instrument_id
  metric
  value
  unit
  currency
  fiscal_period
  period_end
  published_at
  known_at
  revision_id?
  source_ref
```

---

## 16. Macro Observation

Conceptual model:

```text
MacroObservation
  observation_id
  series_id
  observation_date
  value
  unit
  published_at
  known_at
  revision_id?
  source_ref
```

Examples:

- USD/TRY,
- policy rate,
- CPI,
- Fed rate.

---

## 17. Context Item

Contextual evidence source:

```text
ContextItem
  context_id
  source_type
  source_id
  title
  content_ref
  event_time?
  published_at
  known_at
  ingested_at
  related_instruments
  reliability
  metadata
```

Possible `source_type` values:

- disclosure,
- news,
- transcript,
- commentary,
- social,
- company IR.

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

A raw artifact preserves original retrieved content.

Conceptual:

```text
RawArtifact
  artifact_id
  media_type
  path
  content_hash
  retrieved_at
  source_ref
```

Examples:

- JSON payload,
- CSV,
- HTML,
- PDF,
- transcript.

---

## 20. Dataset Snapshot

A `DatasetSnapshot` is an immutable versioned analytical input.

Conceptual:

```text
DatasetSnapshot
  dataset_id
  dataset_type
  version
  schema_version
  universe_version?
  coverage
  provider_refs
  raw_artifact_refs
  content_hash
  created_at
  warnings
```

Research should reference snapshots rather than "whatever the provider currently returns."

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
  state
  dataset_snapshot_ids
  tool_versions
  scenario_version
  strategy_version?
  evidence_bundle_id?
  backtest_result_id?
  AI_explanation_id?
  human_review_id?
  final_status
```

---

## 23. Scenario Definition

A `ScenarioDefinition` describes a research question template.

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

A `StrategyDefinition` represents an explicit rule set.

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
  parameters
  version
  created_at
  rationale
```

This prevents silent parameter mutation.

---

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
  dataset_snapshot_ids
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

An `EvidenceItem` is one inspectable claim-supporting or claim-contradicting piece of evidence.

Conceptual:

```text
EvidenceItem
  evidence_id
  run_id
  evidence_type
  statement
  structured_value?
  source_refs
  artifact_refs
  supports_or_contradicts
  confidence_or_quality?
```

---

## 30. Evidence Bundle

Conceptual:

```text
EvidenceBundle
  evidence_bundle_id
  run_id
  observed_context_refs
  committed_evidence_ids
  contradicting_evidence_ids
  warnings
```

The final AI explanation should rely primarily on committed evidence.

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

## 32. Harness State

Possible reference states:

```text
CREATED
QUESTION_VALIDATED
PLAN_APPROVED
DATA_ACQUIRED
DATA_QUALITY_CHECKED
ANALYSIS_EXECUTED
BACKTEST_EXECUTED
EVIDENCE_ASSEMBLED
RISK_REVIEWED
AI_EXPLANATION_GENERATED
HUMAN_REVIEW_PENDING
ACCEPTED
REJECTED
INCONCLUSIVE
CLOSED
```

Not every run requires every state.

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
  prompt_version
  schema_version
  created_at
```

---

## 36. Human Review

Conceptual:

```text
HumanReview
  review_id
  run_id
  decision
  reason?
  notes?
  reviewed_at
```

Possible decisions may include:

- accept,
- reject,
- modify,
- ignore,
- request_more_analysis.

Exact values are still open.

---

## 37. Final Research Status

Reference statuses:

```text
SUPPORTED
WEAKLY_SUPPORTED
CONTRADICTED
INCONCLUSIVE
BLOCKED_BY_DATA_QUALITY
```

These are research statuses, not trading actions.

---

## 38. Outcome Evaluation

A later evaluation of a completed run:

```text
OutcomeEvaluation
  outcome_id
  run_id
  evaluation_horizon
  evaluated_at
  instrument_return
  benchmark_return
  maximum_drawdown?
  scenario_specific_metrics
  outcome_label?
  notes?
```

It must not overwrite the original run.

---

## 39. Human Decision vs Execution

HARNS must preserve the distinction:

```text
ResearchRun
   |
HumanReview
   |
Possible ExecutionRecord
```

A future `ExecutionRecord` may represent an actual transaction.

The exact implementation is unresolved and should not be part of the course core yet.

Potential conceptual fields, if later adopted:

```text
ExecutionRecord
  execution_id
  instrument_id
  side
  quantity
  fill_price
  executed_at
  account_ref?
  source
```

This model is intentionally provisional.

---

## 40. Portfolio

Portfolio is future scope.

Potential conceptual model:

```text
Portfolio
  portfolio_id
  base_currency
```

Potential owned concepts:

- holdings,
- cash,
- cost basis,
- exposure,
- valuation,
- allocation,
- performance.

Portfolio state must remain separate from historical research/backtest state.

---

## 41. Alert

Future concept:

```text
Alert
  alert_id
  trigger_type
  instrument_or_universe
  condition
  research_required
  status
```

Alerts should not bypass the research harness.

---

## 42. Model Signal

Future ML concept:

```text
ModelSignal
  model_id
  model_version
  target
  score_or_probability
  feature_set_version
  training_dataset_version
  evaluation_summary
  generated_at
```

A model signal is evidence, not authority.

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
- prompt,
- ML model,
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
- AI explanation,
- human review.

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
- and infrastructure/vendor details do not leak into core concepts.
