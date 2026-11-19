# Reported Financial Margins Implementation Plan

> **For agentic workers:** Use native superpowers:executing-plans with test-first
> verification and one fresh whole-branch review before GitHub integration.

**Goal:** Derive source-linked margins and guarded same-filing period comparisons.
**Architecture:** Pure analytics over ReportedFact; separate immutable import artifact.
**Tech Stack:** Existing Python/Decimal/dataclasses/pytest; no new dependencies or SQL.
**Spec:** `docs/superpowers/specs/2026-11-19-reported-financial-margins-design.md`.

## Global Constraints

- Only operating and net profit margins; EBITDA/net-debt-to-EBITDA stay unsupported.
- Never splice filings or infer accounting compatibility, YTD quarters or growth.
- Preserve source/fact artifacts and historical ineligibility; version actual manifests.
- Default numeric comparisons blocked; descriptive mode preserves unverified basis.

## Review Focus

- Same-filing, context-column, date-window, scope and currency matching.
- Duplicate/absent/zero/nonfinite inputs and ambiguous comparative periods.
- Decimal arithmetic independent of both ambient and process defaults.
- Descriptive differences cannot appear verified or be confused with relative growth.
- Schema-2/3 source-manifest compatibility and exact source/fact artifact lineage.

### Task 1: Pure reported metrics

**Files:** Create `src/harns/analytics/fundamentals.py`, `tests/test_fundamentals.py`.
- [ ] Write independent expected-value and boundary tests; observe RED.
- [ ] Implement immutable context/metric/comparison/result records and exact matching.
- [ ] Verify GREEN, full tests/lint/types; commit.

### Task 2: Import composition

**Files:** Modify application/disclosures.py, interfaces/{cli,disclosures,disclosure_research}.py,
relevant import/CLI tests and owning docs.
- [ ] Test new metrics artifact, manifest 3, default/descriptive modes and preserved refs.
- [ ] Observe RED, implement integration and schema-2/3 compatibility; observe GREEN.
- [ ] Two retained-file CLI probes, full PostgreSQL suite, Ruff and strict uncached mypy.
- [ ] Update owning docs and commit actual verification.

### Task 3: Review and package

- [ ] Fresh whole-branch review and one RED→GREEN fix pass for important findings.
- [ ] Clean tracked-source build and isolated offline installed import/replay proof.
- Integration gate: push PR, check current-head CI, merge and fast-forward main under
  the user's existing authorization.
