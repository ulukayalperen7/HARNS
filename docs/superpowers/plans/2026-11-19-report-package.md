# Research Report Package Implementation Plan

> **For agentic workers:** Use executing-plans inline, TDD and one fresh whole-branch review.

**Goal:** Export readable, source-pinned scenario/performance reports with honest coverage.
**Architecture:** Bounded stored-view assembly over immutable report artifacts; no new financial authority.
**Tech Stack:** Existing Python JSON/hash/artifact/repository ports; no dependencies.
**Spec:** docs/superpowers/specs/2026-11-19-report-package-design.md

## Review focus
Do not count benchmark/peer inputs as target coverage. Hashes prove byte consistency, not
financial truth. Missing scenarios and source blocks cannot become completion labels.
Untrusted cell text must not create Markdown rows. Exports cannot overwrite conflicting files.

### Task 1: Package and export
**Files:** application/report_package.py; tests/test_report_package.py.
**Interfaces:** build_report_package(attempt_id,index:bytes,artifacts,repository)->CompletedRun;
export_report_package(run_id,artifacts,repository,directory)->None.
- [x] Real fixture report views, coverage, missing slots, type/version/hash/bounds/forgery,
  safe export/retry and table-escape cases RED/GREEN.

### Task 2: CLI and actual package
**Files:** interfaces/report_package.py; interfaces/research.py; interfaces/cli.py;
tests/test_postgres.py; docs/DATA_DICTIONARY.md and report/status/development docs.
- [x] CLI/PG publication/export/replay verification RED/GREEN.
- [x] Generate private actual package and disclose missing coverage/source gaps.
- [x] Full PG/lint/types, clean archive/installed package, fresh review and verified fixes.
- [x] Commit/push, six current-head CI checks and authorized merge (PR35).
