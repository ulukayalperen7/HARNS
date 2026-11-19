# Controlled retained-scenario recipes

The user authorizes the next own-harness milestone: bind existing financial scenarios
to fixed application controls before model/runtime and external-client integration.
This slice reviews retained calculations using original inputs/versions; it does not
fetch data, originate a new strategy calculation, approve sources or invoke a model.

## Approach

Reuse the five deterministic publishers and exact read-only reproduction. Rewriting
their calculations would fork financial authority. Accepting report claims from their
hash alone would miss a forged but internally well-hashed result. Therefore a fixed
registry checks requested kind, cutoff and mode, reconstructs every stored parameter,
and reproduces the report with RetainedArtifacts and ReproducedResearch.

Supported kinds: catch-up, weekday, technical-events, disclosure-reaction, fx-stock.
Daily scenarios require an exact date; disclosure/FX require an exact aware instant.
Dates/instants cannot be substituted or widened. Unknown versions/parameters and
unreconstructable issuer bindings reject explicitly. Financial inputs/reports are bounded
16MiB and remain separately addressable; controller outputs stay under256KiB.

## Controlled workflow

The registered tools reproduce the retained study, check quality, admit analysis and
historical-result references, assemble candidate references and record conservative risk.
Tools receive only pinned request/source references, never caller-supplied code, gates,
actor roles or arbitrary plans. Quality stops dependent admissions. A blocked path records
diagnostics and explicit skips; an available descriptive path remains INCONCLUSIVE /
INVESTIGATE without a historical-eligibility upgrade. These are event-study recipes, not
claims that executable strategy backtests or full question adjudication ran.

A recipe configuration pins source run/report, kind, exact cutoff, mode and recipe1.
The registered diagnostic/review template supplies policy approval attribution internally;
it does not grant evidence approval or user authentication. Lifecycle commands are derived
from this recipe rather than exposed to callers. Normal completion stops at
HUMAN_REVIEW_PENDING; AI/claim generation skips because this slice invokes no model.
Reproduction/integrity failures after request admission record sanitized FAILED diagnostics,
while malformed requests reject before session creation.

## Retry, concurrency and cancellation

One creation attempt identifies a pinned recipe request. Repository creation-attempt lookup
finds an existing header; same-input retries reuse its timestamp and state, changed inputs
conflict. Stage attempt IDs derive from run/stage. Concurrent equivalent requests reuse the
winning immutable command, including its timestamp; incompatible requests cannot reuse it.
Every resume verifies retained history and source reproduction. Read-only financial
reproduction may repeat; no exactly-once external-effect guarantee is made. No financial
snapshots or calculation records are published. Cancellation/terminal failure prevent new
stage transitions; existing evidence and diagnostics remain addressable.

## Outputs and boundaries

The CLI prints harness header, bounded tool receipts and source/result references.
Descriptive measurements remain in their original source JSON with warnings and quality
diagnostics; they are not copied into a large model context. Candidate references are not
committed evidence. Human review, strong signal criteria, final explanation verification,
own-model interaction and MCP stay in their subsequent milestones. Lifecycle rules1 and
all existing financial/replay contracts remain unchanged.

## Acceptance

Authored tests cover every kind, strict/descriptive modes, parameter/version/cutoff mismatch,
forged reports, missing artifacts, source flags, blocked admission, custom technical
parameters, issuer attachments, retry/cancellation and interleaved equivalent requests.
PostgreSQL tests verify restart and safe creation lookup. Real retained five-question
strict/descriptive sources produce inspected receipts without changing financial record
counts. Clean archive/wheel and isolated installed execution reproduce the same outcomes.
