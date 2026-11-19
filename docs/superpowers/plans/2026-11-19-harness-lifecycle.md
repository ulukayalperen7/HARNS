# Durable Harness Lifecycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist controlled lifecycle transitions and immutable audit events across restart.
**Architecture:** Typed application contracts and trusted transition service over a repository
protocol; separate PostgreSQL adapter with row-locked atomic updates. Financial tools remain unchanged.
**Tech Stack:** Python3.13, psycopg3, existing artifact store, PostgreSQL17, pytest.
**Spec:** `docs/superpowers/specs/2026-11-19-harness-lifecycle-design.md`

## Global Constraints

- Configuration JSON object up to64KiB; stage artifacts at most16MiB.
- No model, MCP, new dependencies, source eligibility upgrades or existing migration edits.
- HUMAN_REVIEW_PENDING is the last normal stage; no self-issued CLOSED or human review.

## Review Focus

- Identical retry after later progress returns its original event, without regressing the header.
- One attempt cannot authorize two different runs or payloads.
- Concurrent commands from one revision cannot both commit.
- Corrupted retained artifacts fail on retry/history, before progress.
- Quality block cannot be bypassed by a completed analysis or stronger assessment.

### Task 1: Application lifecycle contract and service

**Files:** Create `src/harns/application/lifecycle.py`, `tests/test_lifecycle.py`.
**Interfaces:** Frozen `HarnessPolicy`, `HarnessRun`, `LifecycleCommand`, `LifecycleEvent`;
`LifecycleRepository` protocol; `LifecycleService.create/advance/history`.

- [ ] Write failing tests for sequential progression, skips, blocked routing, actor restrictions,
  immutable assessment, terminal cancellation/failure, retry conflicts and artifact corruption.
- [ ] Run focused tests and observe missing implementation failures.
- [ ] Implement bounded typed serialization and transition checks; pure in-memory test repository
  preserves the same compare-and-swap contract as PostgreSQL.
- [ ] Run focused tests, Ruff and mypy. Commit application foundation.

### Task 2: Atomic PostgreSQL journal and real-source validation

**Files:** Create `src/harns/storage/lifecycle.py`, `src/harns/storage/lifecycle.sql`,
`tests/test_lifecycle_postgres.py`; modify migration list in `storage/postgres.py`.
**Interfaces:** `PostgresLifecycleStore(dsn, schema='harns')` implements LifecycleRepository;
the existing PostgresResearchStore.migrate installs the append-only third migration.

- [ ] Write failing PostgreSQL tests for restart, concurrent retries/competing revisions,
  rollback, immutable journal and cross-run attempt conflict.
- [ ] Run focused tests and observe failures before adapter implementation.
- [ ] Implement row-locked transaction, compare-and-swap and immutable event triggers.
- [ ] Run PostgreSQL tests and full suite with isolated database, lint/format/types.
- [ ] Run a private retained-source diagnostic workflow and verify restart/history; verify
  archive/wheel installation, seek one independent whole-branch review, fix material findings
  with red/green tests and commit. Update WORKFLOW_CONTROL and IMPLEMENTATION_STATUS.
- [ ] Push PR, wait for exact-head CI and merge under existing user authorization.
