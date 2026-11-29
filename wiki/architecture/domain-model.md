# HARNS — Domain Model

This glossary defines the identities and relationships used across HARNS. Conceptual
records below describe their meaning. For implemented schemas and operational behavior,
see the [data contract](../domains/market-data/provenance.md),
[harness policy](../domains/harness/ai-policy.md) and [implementation status](../project/implementation-status.md).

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

## 3. Instrument

An instrument is a venue-specific listing or pair with a stable internal identity.
Its issuer, venue, asset class and quote or base asset identify different properties.
A ticker or provider alias can change while the instrument retains its identity.
Effective dates and knowledge cutoffs determine which alias a caller can use.
[Identity and alias contract](../domains/market-data/provenance.md#implemented-identity-operations)

## 9. Universe

A universe defines a named group of instruments. Its dated membership revision
determines the selected set. A frozen selection pins the revision and instrument
records for a study. Classification supplies the sector or industry under a
particular map. A course cohort and an official historical index constituent list
require different sources. [Universe operations](../domains/market-data/provenance.md#implemented-universe-operations) · [Course selection](../project/course/cohort-and-index.md)

## 12. Capability and Coverage

Capability describes the type of input an instrument or market can support.
Coverage describes the observations a provider can supply for the requested
instrument, time range and basis. An equity may support fundamentals even if
the selected source lacks a filing for the requested period.

## 20. Dataset Snapshot

A price snapshot is an immutable publication with a snapshot ID, a capture reference
and, when available, normalized prices. A research run pins the concrete snapshot IDs.
A session label, period end, source publication time and local ingestion time
answer different questions. [Snapshot manifest](../domains/market-data/provenance.md#24-dataset-snapshot-and-manifest) · [Time semantics](../domains/market-data/provenance.md#15-time-semantics)

## 22. Research Run

A run binds the question, selections, parameters and cutoff to a result. The
financial calculation and the harness lifecycle have distinct identities. Events
record operational progress, failure, cancellation or skipped stages and reference
the evidence for each transition. [Lifecycle contract](../domains/harness/workflow-control.md#durable-lifecycle-foundation)

## 25. Strategy Definition

A scenario specifies a question and the measurements that answer it. A strategy
defines signals, entries, exits and risk behavior. A variant pins a configuration
of those rules. An event study retains the detected events and outcome coverage.
A strategy backtest also retains simulated orders, fills, costs, equity and a
declared benchmark. [Research protocol](../domains/research/methodology.md#minimum-research-protocol) · [Execution rules](../domains/research/backtesting/engine.md)

## 29. Evidence Item

An item links an inspectable observation to a claim, with its supporting or
contradicting role. A measured value retains its units, period, source and locator.
A quoted statement is evidence of what the speaker said. Its financial content
can require independent corroboration.

## 30. Evidence Bundle

A bundle binds the evidence selected under a registered policy to the run.
Required measurements, caveats and material contradictions travel together.
Observed but uncommitted context remains distinguishable from admissible support
for an explanation. [Evidence policy](../domains/harness/ai-policy.md#12-evidence-model)

## 35. AI Explanation

An interpretation attempt binds its input evidence, prompt, model profile and
settings to a retained response and verification outcome. Replaying the saved
response requires its original provenance. New inference produces a separate
attempt. [Verification and replay](../domains/harness/ai-policy.md#local-interpretation-and-replay)

## 36. Human Review

A review binds the reviewer's disposition and note to a verified interpretation.
Further reviews append to the same history. Closing a supported study pins the
specific review and the measured assessment. Accepting a result records no
transaction. [Review and closure](../domains/harness/ai-policy.md#19-human-review)

## 37. Final Research Status

The lifecycle supports the following measured assessments. An assessment may be
absent until a gate records one.

```text
SUPPORTED
WEAKLY_SUPPORTED
CONTRADICTED
INCONCLUSIVE
BLOCKED_BY_DATA_QUALITY
```

The assessment describes the evidence for the question. Lifecycle state describes
operational progress. A human disposition describes the reviewer's decision.
[Lifecycle definitions](../../src/harns/application/lifecycle.py)

## 38. Outcome Evaluation

A proposed later evaluation would compare a preserved hypothesis with outcomes
observable after its original cutoff. It requires the original target, horizon,
success criterion and evidence. A reviewer's disposition supplies no directional
forecast. [Outcome evaluation decision](../project/open-questions.md#post-mvp)

## 40. Portfolio

The local research portfolio holds manually entered lots. A descriptive valuation
binds a holding to a selected price observation and share basis. Historical simulated
positions belong to the backtest ledger. [Holdings](../domains/market-data/sqlite-workspace.md#manual-research-portfolio) · [Valuation](../domains/desktop/bridge.md#working-application-surface)

## 42. Model Signal

A proposed predictive signal would be a versioned analytical input with a specified
target and evaluation. The course language model interprets evidence under harness
control. [Course model scope](../domains/harness/ai-policy.md#22-course-llm-development-and-future-machine-learning)
