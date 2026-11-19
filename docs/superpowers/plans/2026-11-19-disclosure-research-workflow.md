# Stored Disclosure Reaction Implementation Plan

> **For agentic workers:** Native superpowers:executing-plans execution with TDD and
> one independent whole-branch review before authorized GitHub integration.

**Goal:** Join archived KAP evidence and pinned price snapshots in a stored reaction report.
**Architecture:** Existing price quality loader, ArtifactStore and CompletedRun; explicit
assumptions enable descriptive analysis without modifying source eligibility.
**Tech Stack:** Existing Python/dataclasses/zoneinfo/pytest/PostgreSQL; no new dependencies.
**Spec:** `docs/superpowers/specs/2026-11-19-disclosure-research-workflow-design.md`.

## Global Constraints

- No inferred publication/known time, eligibility upgrade, network/SQL/dependency changes.
- Preserve strict calculator defaults and existing stored research reports.
- Descriptive runs require explicit timezone/full/half-close assumptions, retained in output.
- Fixed source/capture and price snapshot references; no silent peer shrinkage or gap repair.

## Review Focus

- Assumptions must remain separate from verified source timestamps and eligibility.
- Unfinished cutoff-day/future bars cannot affect quality gates or measurements.
- Reject cross-issuer, duplicate-instrument, price-role/currency and corrupt evidence inputs.
- Same attempt/input is idempotent; changed assumptions conflict; replay needs only report.
- Manifest parsing/errors must not leak private paths/source content or accept unsafe refs.

### Task 1: Explicit descriptive availability

**Files:** Modify `src/harns/analytics/disclosure.py`, `tests/test_disclosure.py`.
- [x] Add failing tests for assumption-only descriptive measurement and strict preservation.
- [x] Implement separate assumed timestamp, output basis/used timestamp and monotonic gates.
- [x] Observe GREEN and run full suite/lint/types; commit the bounded core extension.

### Task 2: Stored workflow and CLI

**Files:** Create `src/harns/application/disclosure_research.py`,
`src/harns/interfaces/disclosure_research.py`, `tests/test_disclosure_research.py`;
modify `interfaces/cli.py`, `interfaces/research.py`, relevant CLI/PostgreSQL tests/docs.
- [x] Test strict block, explicit assumptions, evidence/price gates, retry/replay/conflicts
  and cutoff/gap invariance; observe RED before implementation.
- [x] Implement existing-store composition, command arguments and safe bounded manifest input.
- [x] Verify authored hand results, PostgreSQL reconnect and real retained-file CLI/replay.
- [x] Full PostgreSQL suite, Ruff lint/format, strict uncached mypy; update owning docs/commit.

### Task 3: Review and package

- [x] Fresh independent whole-branch review; one RED→GREEN fix pass for important findings.
- [x] Clean tracked-source build and offline installed command proof; record actual results.
- Integration gate: push PR, verify current-head CI, merge and fast-forward main using
  the user's existing authorization.
