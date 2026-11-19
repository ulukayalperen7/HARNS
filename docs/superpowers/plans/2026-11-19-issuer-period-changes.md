# Issuer Period Changes Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with TDD and one fresh review.

**Goal:** Publish source-linked guarded period changes and compose into disclosure runs.
**Architecture:** Pure comparisons, separate immutable artifact, optional CLI/workflow flag.
**Tech Stack:** Existing Python/Decimal/ArtifactStore/pytest only.
**Spec:** docs/superpowers/specs/2026-11-19-issuer-period-changes-design.md

## Global constraints

No changes to existing issuer artifact schemas/bytes; no fabricated comparability.
No cross-source-vintage arithmetic, YTD annualization or improvement/causality labels.

## Review focus

- Exact calendar-window/source/issuer/scope/unit matching and ambiguous duplicates.
- Missing/unknown accounting or inflation metadata excludes numeric changes.
- Extreme Decimal arithmetic and ambient context cannot corrupt unrelated output.
- Strict/future source attachments expose no comparison values.
- Existing report/retry identity remains unchanged without the explicit flag.

### Task 1: Pure comparison and publication

**Files:** analytics/issuer_changes.py, application/issuer_changes.py,
application/issuer_transcription.py (expose existing validated measure parser),
tests/test_issuer_changes.py, tests/test_issuer_changes_import.py.
**Interfaces:** compare_issuer_metrics(metrics, descriptive=False);
publish_issuer_changes(manifest, artifacts, descriptive=False).
- [x] Write independent/gate/integrity tests and observe RED.
- [x] Implement pure changes and separate publication; observe GREEN.
- [x] Full tests/lint/mypy and cohesive commit.

### Task 2: CLI and workflow

**Files:** interfaces/issuer_metrics.py, interfaces/cli.py,
interfaces/disclosure_research.py, application/disclosure_issuer.py,
application/disclosure_research.py; tests and owning docs.
- [x] Test standalone command and optional attachment flag, observe RED.
- [x] Implement bounded composition without changing baseline reports, observe GREEN.
- [x] Full PG/Ruff/mypy, private source proof and installed-package verification.
- [x] Fresh independent review and one RED/GREEN fix pass.
- Integration gate: PR/current-head CI/authorized merge.
