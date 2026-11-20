# Architecture Decision Records

Architecture Decision Records (ADRs) document significant architectural decisions, why they were made, the alternatives considered, and their consequences. The current design contracts belong to the [owning documents](../DEVELOPMENT.md#documentation-ownership); ADRs record the reasoning behind those contracts.

## Process

1. Create or revise an ADR only for a meaningful architectural boundary or lasting trade-off. Routine implementation and library changes do not automatically need an ADR.
2. Discuss the decision with the contributors. Keep unresolved choices in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md), rather than describing them as accepted.
3. Record the decision, alternatives, rationale, consequences, status, and actual decision or revision date. Acceptance requires contributor agreement; writing a proposal is not acceptance.
4. Update the authoritative documentation when the decision changes. Do not duplicate detailed schemas or workflow rules inside ADRs.
5. Normally preserve an accepted ADR and add a new numbered ADR when a settled decision is replaced. During the current **pre-implementation planning** phase, an explicitly documented in-place revision is also permitted by contributor agreement. Such a revision must say what changed and why; it must not imply that infrastructure has already been deployed.
6. Keep ADR links valid. Do not renumber existing records casually or create records for minor implementation details.

Supported statuses are **Proposed**, **Accepted**, **Superseded**, and **Rejected**. An accepted architecture decision is not proof that its implementation has been completed or verified.

## ADR Index

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-python-modular-monolith-with-inward-dependencies.md) | Python modular monolith with inward dependencies | Accepted |
| [0002](0002-provider-independent-canonical-data-contracts.md) | Provider-independent canonical data contracts | Accepted |
| [0003](0003-local-storage-and-immutable-dataset-publication.md) | Shared PostgreSQL, private artifact storage, Parquet and immutable dataset publication | Accepted |
| [0004](0004-separate-scenarios-strategies-and-historical-evaluation.md) | Separate scenarios, strategies and historical evaluation | Accepted |
| [0005](0005-harns-owned-harness-and-controlled-ai-boundary.md) | HARNS-owned harness and controlled AI boundary, including external MCP | Accepted |
| [0006](0006-immutable-research-history-and-explicit-replay.md) | Immutable research history and explicit replay | Accepted |
| [0007](0007-local-desktop-workspaces.md) | Device-local SQLite desktop workspaces and the Python/UI boundary | Accepted |

**ADR 0003 note:** The existing filename was retained to preserve links. Its content was revised during pre-implementation planning from the original local SQLite decision to the shared-storage architecture. The ADR itself records the prior decision and the reason for the revision. **Supabase is a preferred candidate, not an operationally verified or mandatory dependency.** PostgreSQL/private-storage setup, quotas, security configuration and recovery tests remain implementation work.

## Decision Scope

These six records capture the accepted **architectural boundaries**. They do not claim that providers, datasets, storage services, models or the course application are already operational.

Model selection and fine-tuning details, data/source access, GPU and inference hosting, evaluation configurations, specific packages, UI choices and other implementation-dependent questions are tracked in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md) or their owning documents until decisions are justified. The model-agnostic harness boundary is already recorded in ADR 0005; there is no need to create another ADR solely to list candidate LLMs.
