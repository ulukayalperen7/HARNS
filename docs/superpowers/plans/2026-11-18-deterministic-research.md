# Deterministic Research Implementation Plan

> Execute inline using superpowers:executing-plans and test-driven-development.

**Goal:** Publish immutable price captures and run/replay a deterministic descriptive
catch-up event study without allowing unverified data into strict historical research.

**Architecture:** PostgreSQL stores immutable manifests and completed runs. A content-
addressed filesystem adapter stores raw captures, canonical Parquet and JSON reports.
Pure analytics are composed by application use cases and a thin CLI.

**Tech Stack:** Python 3.13, psycopg 3, PyArrow, pytest, existing uv/Ruff/mypy.

**Spec:** `docs/superpowers/specs/2026-11-18-deterministic-research-design.md`

## Global constraints

- Financial calculations stay deterministic and model-independent.
- Unknown session/publication/adjustment eligibility blocks strict research.
- Never fill gaps or reinterpret provider labels as an official exchange calendar.
- No cloud AI, model dependencies, private data or generated artifacts in Git.
- Shared deployment is not assumed; local storage is explicitly a local/test adapter.

## Review focus

- Partial writes and corrupt artifacts must never become readable published inputs.
- Same-attempt concurrent publication must yield one identity or a conflict.
- Missing intermediate prices must not turn session horizons into row-count horizons.
- Appended future observations must not change a past analysis.
- Descriptive outputs must not claim strict historical validity or candidate eligibility.

## Task 1: Immutable snapshot publication

Files: `src/harns/application/snapshots.py`, `src/harns/storage/{__init__,artifacts,
postgres,prices}.py`, `src/harns/storage/schema.sql`, `tests/test_snapshots.py`,
`tests/test_postgres.py`, dependency files and CI integration job.

- [x] Write failing tests for immutable artifacts, Parquet roundtrip and failed publication.
- [x] Implement `ArtifactRef`, `ArtifactStore`, `SnapshotManifest`, `SnapshotRepository`
  and `publish_acquisition` with a concrete verified local artifact adapter.
- [x] Write failing real PostgreSQL tests for transaction publication, idempotency,
  conflicting/concurrent attempts and immutable records.
- [x] Implement a versioned SQL schema and `PostgresResearchStore` adapter; run tests.
- [x] Commit the tested snapshot foundation.

## Task 2: Pure catch-up measurements

Files: `src/harns/analytics/{__init__,catchup}.py`, `tests/test_catchup.py`.

- [x] Write failing hand-calculated tests for peer median/rank, relative outcomes,
  gap closure, false positives, overlap and incomplete horizons.
- [x] Implement `CatchUpConfig` and `analyze_catchup` over explicit prices/sessions.
- [x] Test missing intermediate bars, pre-cutoff history and future-bar invariance.
- [x] Run the full suite and commit the calculations.

## Task 3: Stored workflow, replay and CLI

Files: `src/harns/application/research.py`, `src/harns/interfaces/cli.py`,
`tests/test_research.py`, `tests/test_cli.py`, README and owning docs.

- [x] Write failing workflow tests for rejected snapshots, strict block, explicit
  descriptive run, pinned input references and corrupt/missing report failures.
- [x] Implement capture publication, run storage and replay composition using ports.
- [x] Add thin CLI commands using environment-supplied database credentials and
  explicit artifact directory; test errors without leaking connection information.
- [x] Document reproducible local commands, current limits and measured verification.
- [x] Run all checks and a real local capture → report → replay demonstration.
- [x] Review the branch, commit and push/open a reviewable PR without merging.

## Completion evidence

Independent branch review found no issues requiring changes. Local verification:
158 tests including isolated PostgreSQL 17, Ruff lint/format, strict uncached mypy,
locked environment sync and source/wheel builds passed. Packaged SQL migrations,
installed-wheel startup/migration and live capture → quality gate → descriptive
measurement → idempotent retry → stored replay were exercised. The live three-stock
retail group remains blocked; the explicitly selected two-stock demonstration is not
course completion. Branch: `feature/deterministic-research`;
review: https://github.com/ulukayalperen7/HARNS/pull/2. Remote CI is verified separately.
