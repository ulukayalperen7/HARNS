# SQLite desktop storage implementation plan

> **For agentic workers:** Use superpowers:executing-plans; independent adapter files have explicit worker ownership.

**Goal:** Run controlled research with a persistent local SQLite file and no database service.
**Architecture:** Existing research/lifecycle ports, separate SQLite adapters, one atomic
connection/schema helper and a thin explicit CLI database selection.
**Tech Stack:** Python3.13 sqlite3, existing artifacts/analytics, pytest and CI.
**Spec:** `docs/superpowers/specs/2026-11-20-sqlite-desktop-design.md`.

## Constraints and review focus

- Preserve PostgreSQL migration bytes, financial formulas and source-quality gates.
- WAL uses corrected upstream runtime branches; local files and short writer locks only.
- Atomic event/header and result/input publication; no writable fallback on read paths.
- Same attempts converge; cross-run, changed-input and stale-revision operations conflict.
- Explicit CLI selection must not leak connection credentials or call PostgreSQL.

### Task 1: Local schema and research publication

Files: `storage/errors.py`, `sqlite_connection.py`, `sqlite.sql`, `sqlite_research.py`,
existing PostgreSQL exception imports and SQLite connection/research tests.
- [ ] Verify schema checksum, reopening, read-only behavior, runtime floor and initialization races.
- [ ] Implement immutable snapshot/run storage with atomic FK input relations and retry conflicts.
- [ ] Verify concurrent equivalent writers and rollback on invalid input references.

### Task 2: Local lifecycle journal

Files: `storage/sqlite_lifecycle.py`, `tests/test_sqlite_lifecycle.py`.
- [ ] Test genesis, progressed creation/retries, attempt namespace collisions and stale commands.
- [ ] Implement atomic journal/header updates and coherent history reads.
- [ ] Verify terminal immutability and rollback on rejected header updates.

### Task 3: Product command integration and proof

Files: CLI/research/lifecycle composition, SQLite CLI/workflow tests and storage docs.
- [ ] Run failing command tests, then inject the selected local repositories.
- [ ] Replay five scenario kinds and run concurrent new weekday requests on SQLite.
- [ ] Compare actual retained-source financial bytes and record bounded workload timings.
- [ ] Run full checks, independent review, installed-wheel proof and exact-head CI before merge.
