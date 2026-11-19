# Durable harness lifecycle foundation

The five-question retained-source rehearsal passes ten exact strict/descriptive
reproductions without changing database counts. Strict financial eligibility remains
blocked. The user authorizes moving into harness work after this review; model training
remains separate.

## Approach and boundary

Extend the HARNS-owned application and PostgreSQL stack. A prompt-only workflow cannot
enforce ordering or survive restart. A framework-owned runtime would reopen ADR0005 and
add an unnecessary dependency. This foundation journals trusted application transitions;
it does not schedule tools, approve evidence, expose MCP, invoke a model or guarantee
exactly-once external side effects. Existing sequential tool control remains intact.

## Contract

An immutable run identity pins a bounded configuration artifact and a named/versioned
policy with explicit history/AI requirements and transition-rules version1. Unsupported
rule versions are rejected; subsequent rule changes must retain their pinned replay behavior.
A current header records lifecycle revision
and a separate optional research assessment. Every change appends an immutable event
containing actor, timestamp, attempt, before/after header, artifact and skip reason.
The canonical stage sequence follows AI_AND_HARNESS. FAILED/CANCELLED are terminal.
HUMAN_REVIEW_PENDING is the final normal stage of this slice: human-review/closure
authorization is a separate adapter, so CLOSED cannot be self-issued here.

Normal progression cannot jump stages. History can skip only under a policy omitting
history; AI/explanation verification skip when AI is omitted. A quality-blocked
assessment requires skipping dependent analysis/history/AI/claim-generation stages even
when the policy requires them, retaining deterministic diagnostics for evidence/risk
and review. Exact skip reasons distinguish policy omission from a data block. Risk review
may discover a data problem after analysis; it records a blocked assessment without
rewriting earlier stages. Skips remain explicit events. Assessment is assigned only by trusted quality
or risk composition; a blocked assessment cannot be upgraded. No source eligibility field
is writable through this API. Actor metadata is audit attribution, not authentication;
there is no untrusted endpoint. New-plan approval attribution requires human or policy,
while normal stage completion is a harness action.

Each creation/transition attempt is unique within the lifecycle repository, independently
of snapshot/completed-run operation namespaces. An identical retry returns its original event even if
the run advanced later; changed payload or reuse across runs conflicts. Timestamp is part
of the pinned command. Concurrent commands for one revision yield at most one transition.
Header update and event insertion commit atomically using a row lock. Events cannot be
updated/deleted. Configuration and event artifact references are size/hash-verified at
application boundaries, including retry and history reads. These prove integrity, not truth.
The application receives an aware UTC timestamp and bounded actor/reason identifiers.
Configuration is a JSON object up to64KiB; stage artifacts are at most16MiB. Header replay
must equal the event chain. A repeatable-read, read-only transaction returns a consistent
header/journal snapshot without taking an update-capable row lock. The inspection CLI
requires an existing artifact directory. No existing immutable migration is edited.

## Acceptance

Prove no jumping, policy skips, blocked routing, immutable assessments/terminal state,
retry conflicts, corrupted artifacts and no model self-approval. PostgreSQL tests cover
restart, same/different concurrent attempts, rollback, immutable events and migration
compatibility. A private actual-source diagnostic run reaches review while preserving
ANALYSIS_UNSAFE upstream; it does not claim financial acceptance or human approval.
