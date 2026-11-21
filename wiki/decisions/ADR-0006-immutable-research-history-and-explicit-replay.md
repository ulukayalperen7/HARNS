# ADR 0006 — Immutable Research History and Explicit Replay

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

Data revisions, changed models and later human disagreement must not silently change what a historical run measured or reported. The course requires evidence, review and decision-log/replay capabilities. HARNS adopts explicit immutability and replay boundaries to make those records interpretable over time.

## Decision

Preserve completed research artifacts, assessments, evidence lineage and original AI artifacts immutably. Pin dataset snapshots and applicable scenario, strategy, tool, configuration and policy versions. Preserve observed context and committed supporting/contradicting evidence with selection provenance, subject to documented retention permissions and limitations.

Lifecycle state, research assessment and human review are separate. Active lifecycle state may progress; completed measurements are not rewritten. Human rejection cannot change the measured research result. Later reviews and outcomes append new records. Changes to analysis create linked new runs rather than overwriting completed runs.

HumanReview is not an actual transaction. Acceptance authorizes no broker action; actual transaction/execution tracking remains deferred.

Replay has three distinct meanings:

1. **Stored view replay:** display original stored artifacts/results without refetching or generating a new model answer.
2. **Deterministic recomputation:** use original snapshots and recorded versions/configuration where available, preserving a separate recomputation record and its limitations.
3. **New AI reinterpretation:** store a new linked interpretation from a current model; do not represent it as historical reproduction.

Preserve original approved AI input/output and model/provider, settings, prompt/schema and verification references where applicable. Current models may contain hindsight knowledge. Version references or a repeated model call do not guarantee the original answer, and bit-for-bit reproduction is not promised when inputs, environments or external model/provider behavior cannot support it.

## Alternatives Considered

- Mutable reports and latest-data recomputation: lose the original basis of a conclusion.
- Current-model regeneration presented as replay: confuses a new interpretation with the historical answer.
- A single combined status: conflates operational progress, measured findings and human disposition.
- Editing a completed run after review: destroys the distinction between original evidence and later analysis.

## Rationale

Historical accountability requires preserving what was actually available, calculated, selected and reported. These guarantees are independent of the current persistence technology and do not require full event sourcing or a transaction-accounting system.

## Consequences

- More artifacts and version references must be retained and kept interpretable.
- Missing artifacts or unavailable environments limit replay/recomputation and must be reported.
- Append-only reviews can disagree with a result without rewriting it.
- New reinterpretations cannot establish original-time predictive skill.

## Links / References

- [Independent states, evidence, human review and replay policy](../domains/harness/ai-policy.md)
- [ResearchRun, evidence and HumanReview entities](../architecture/domain-model.md)
- [Data visibility, provenance and retention](../domains/market-data/provenance.md)
- [Storage and snapshot publication](ADR-0003-local-storage-and-immutable-dataset-publication.md)
- [Deferred transaction/account questions](../project/open-questions.md)
