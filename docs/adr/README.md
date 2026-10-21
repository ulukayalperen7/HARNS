# Architecture Decision Records

ADRs record significant accepted architectural decisions, their alternatives and consequences. Current contracts remain in the [owning documents](../DEVELOPMENT.md#documentation-ownership).

## Process

1. Check that the decision addresses a real architectural boundary or lasting trade-off.
2. Discuss a concrete proposal; unresolved choices remain in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md).
3. Use sequential filenames such as `0001-use-modular-monolith.md` when ADR creation is approved.
4. Record status as Proposed, Accepted, Superseded or Rejected. Acceptance requires explicit contributor review; writing a draft does not accept it.
5. Link affected contracts and update them when the decision is accepted.
6. Preserve accepted history. A changed decision gets a new ADR referencing the superseded record.

An ADR contains title, status, actual decision/review date, context, alternatives considered, decision, rationale, consequences/limitations, and links. Do not invent a date or create records for trivial implementation details.

## ADR Index

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-python-modular-monolith-with-inward-dependencies.md) | Python modular monolith with inward dependencies | Accepted |
| [0002](0002-provider-independent-canonical-data-contracts.md) | Provider-independent canonical data contracts | Accepted |
| [0003](0003-local-storage-and-immutable-dataset-publication.md) | Local storage and immutable dataset publication | Accepted |
| [0004](0004-separate-scenarios-strategies-and-historical-evaluation.md) | Separate scenarios, strategies and historical evaluation | Accepted |
| [0005](0005-harns-owned-harness-and-controlled-ai-boundary.md) | HARNS-owned harness and controlled AI boundary, including external MCP | Accepted |
| [0006](0006-immutable-research-history-and-explicit-replay.md) | Immutable research history and explicit replay | Accepted |

Provider/package choices, specific statistical thresholds, UI, ML, broker and hosted infrastructure decisions remain outside these accepted records and are tracked in [OPEN_QUESTIONS](../OPEN_QUESTIONS.md).
