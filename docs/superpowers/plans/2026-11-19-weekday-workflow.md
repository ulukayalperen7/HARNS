# Weekday Workflow Implementation Plan

**Goal:** Persist/replay quality-gated weekday measurements from one pinned snapshot.
**Architecture:** New application use case reuses CompletedRun, ResearchRepository,
ArtifactStore and replay; thin CLI composition. No financial formulas in orchestration.
**Spec:** `docs/superpowers/specs/2026-11-19-weekday-workflow-design.md`.
**Execution:** Native test-first under the user's continue/integrate authorization.

## Files / review focus

Create `application/weekday_research.py`, `tests/test_weekday_research.py`.
Modify `interfaces/cli.py`, `interfaces/research.py`, `tests/test_cli.py`,
`tests/test_postgres.py` and owning operations/architecture/development/roadmap docs.
No root dependencies, SQL, catch-up behavior or model changes.
Review: strict/rejected bypass, source semantics, independent warm-up/calendar gaps,
future metadata leakage, corrupted artifacts, retry conflicts and cross-connection replay.

## Tasks

- [x] Write failing workflow/CLI tests; implement ordered `run_weekday` with safe report.
- [x] Add PostgreSQL and CLI checks: full suite 233 passed with real PostgreSQL 17.
- [x] Demonstrate strict block, descriptive pinned THYAO result, identical retry/replay.
- [x] Update owning docs; lint/format and uncached strict mypy pass.
- [x] Fresh review: no important findings; reviewer passed 53 focused tests.
- [x] Clean tracked-source sdist/wheel build, package inspection and offline installed CLI help.
- [x] Publish [PR #6](https://github.com/ulukayalperen7/HARNS/pull/6).

Integration gate: successful CI on the exact PR head before the authorized merge.
