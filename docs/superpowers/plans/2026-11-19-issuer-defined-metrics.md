# Issuer Metrics Implementation Plan

> **For agentic workers:** Native superpowers:executing-plans with TDD and one fresh
> whole-branch reviewer before the user's authorized PR integration.

**Goal:** Calculate source-defined EBITDA margins and guarded leverage recomputations.
**Architecture:** Domain observations, pure analytics, standalone hash-verified artifact.
**Tech Stack:** Existing Python/Decimal/dataclasses/pytest; no new runtime dependencies.
**Spec:** `docs/superpowers/specs/2026-11-19-issuer-defined-metrics-design.md`.

## Global Constraints

- No company-specific formulas, automatic PDF extraction, KAP schema or CLI changes.
- Reported leverage stays separate from independently computed leverage.
- No quarter/YTD annualization; all observations/derived results remain ineligible.
- Source hashes verified; transcription/page/definition/publication claims remain unverified.

## Review Focus

- Exact source/context matching and ambiguous duplicate observations.
- Twelve-month endpoint alignment; matching nominal/inflation accounting metadata.
- Negative debt/loss EBITDA, nonpositive denominators and extreme Decimal values.
- Unused/missing/corrupted source references and stable publication JSON.
- No promotion of observed ratios, transcriptions or partial definitions into verified facts.

### Task 1: Domain and pure ratios

**Files:** Create domain/issuer_metrics.py, analytics/issuer_metrics.py,
tests/test_issuer_metrics.py.
- [ ] Write independent values and boundary tests; observe RED.
- [ ] Implement validated source observations and guarded ratio calculations; observe GREEN.
- [ ] Full tests/lint/types and cohesive commit.

### Task 2: Immutable evidence publication

**Files:** Create application/issuer_metrics.py, tests/test_issuer_metrics_import.py;
update relevant owning docs.
- [ ] Test artifact integrity/source linkage and stable rendering; observe RED.
- [ ] Implement standalone source-claim publication; observe GREEN.
- [ ] Private official-source probe with explicit transcription/definition limits.
- [ ] Full PG suite, Ruff, strict uncached mypy and docs/commit.

### Task 3: Review and package

- [ ] Fresh independent review and one RED→GREEN fix pass for important findings.
- [ ] Clean tracked-source build and offline installed API proof.
- Integration gate: push PR, verify current-head CI, merge and fast-forward main.
