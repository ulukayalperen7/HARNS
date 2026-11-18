# Stored Reversal Workflow Plan

**Goal:** Quality-gated OHLC snapshot → technical measurements → immutable report/replay.
**Spec:** `docs/superpowers/specs/2026-11-19-reversal-workflow-design.md`.
**Execution:** Native test-first; verified integration authorized by user.

Files: new `application/price_research.py`, `application/reversal_research.py`,
`tests/test_reversal_research.py`; adapt `application/weekday_research.py` to shared loader;
CLI composition and tests, PostgreSQL integration test and owning operations/docs.
No root dependencies, SQL or existing calculator changes.

Review focus: preserved weekday report behavior, strict/rejected/semantic/volume gates,
calendar bounds and gaps, future prices/current metadata, corruption, retries and replay.

- [x] Failing technical workflow/CLI tests; original THYAO run identities/report hashes
  preserved under matching-attempt recomputation in both modes.
- [x] Extract shared price-input quality policy; add technical workflow and CLI.
- [x] PostgreSQL/CLI tests and live pinned ASELS strict/descriptive/retry/replay demonstration.
- [x] Full suite: 278 passed with PostgreSQL 17; owning docs updated.
- [x] Fresh independent review: no important findings, 46 focused tests passed.
- [x] Lint/format/types, clean build, byte-for-byte module/artifact inspection and offline
  installed CLI check; publish [PR #8](https://github.com/ulukayalperen7/HARNS/pull/8).

Integration gate: successful checks on the exact PR head before the authorized merge.
