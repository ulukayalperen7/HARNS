# Weekday product slice implementation plan

> **For agentic workers:** Use superpowers:executing-plans task by task; independent owned modules may be implemented in parallel.

**Goal:** Start a new controlled analysis and produce a readable local report.
**Architecture:** Typed preparation, an application-owned lifecycle recipe, existing
weekday publisher and read-only reproduction, with a thin CLI and escaped HTML view.
**Tech Stack:** Existing Python/PostgreSQL/artifact ports, pytest, dependency-free HTML.
**Spec:** `docs/superpowers/specs/2026-11-20-weekday-product-design.md`.

## Global constraints

- No formula/model/MCP/provider/dependency changes; stop at human review pending.
- Bound source bytes at16MiB and manifest/configuration JSON at64KiB.
- Preserve strict data blocks and conservative descriptive results.
- Explicit attempt IDs; export paths are not calculation identity.

## Review focus

Uncertain financial commits, cancellation races, changed snapshot metadata, forged
stage proofs, read-only inspection and HTML injection must not invent successful work.

### Task 1: Request/preparation

Files: `application/weekday_requests.py`, `tests/test_weekday_requests.py`.
- [ ] Test exact roundtrip/types, source bounds/corruption and rejected snapshots.
- [ ] Implement `WeekdayRequest` and `prepare_weekday`, without calculation publication.
- [ ] Run focused tests and inspect the worker diff.

### Task 2: Controlled origination

Files: `application/weekday_analysis.py`, weekday analysis application/PostgreSQL tests.
- [ ] Write failing quality-order, retry, lost-ack, cancellation and integrity tests.
- [ ] Implement stable publication/stage attempts with pinned configuration/proofs.
- [ ] Verify completed views by exact reproduction without writes.
- [ ] Prove concurrent PostgreSQL retries converge to one financial result/history.

### Task 3: CLI and report

Files: CLI/research composition, `interfaces/weekday_analysis.py`,
`interfaces/weekday_report.py`, associated tests and usage documentation.
- [ ] Test command wiring/outcome codes, export conflicts and HTML escaping.
- [ ] Implement analyze/inspect commands and standalone Turkish report.
- [ ] Run full checks, actual retained-source proof, installed-package proof and review.
- [ ] Commit/push, wait for exact-head CI and merge the authorized milestone.
