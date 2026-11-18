# Technical Reversal Pilot Plan

**Goal:** Pure, causal lower-Bollinger cohort measurements on a scheduled grid.
**Spec:** `docs/superpowers/specs/2026-11-19-reversal-indicators-design.md`.
**Execution:** Native test-first, under the user's continue authorization.

## Files / review focus

Create `analytics/indicators.py`, `analytics/reversal.py`, `tests/test_indicators.py`,
`tests/test_reversal.py`; update owning research/development/roadmap docs. No acquisition,
workflow, CLI, SQL or root dependency changes. Review Wilder seeds/flat RSI, ATR/Supertrend
initialization, Ichimoku shift, delayed pivot, missing-session state resets, cohort
unknowns, outcome availability and future-data independence.

- [x] Hand-calculated indicator tests, red run, implementation and green verification.
- [x] Event/cohort/outcome tests, red run, implementation and green verification.
- [x] Gap, future, boundary, precision and malformed-input regressions.
- [x] Pinned ASELS descriptive probe and owning docs; 265-test PostgreSQL suite,
  lint/format and strict uncached types pass.
- [x] Fresh independent review: no actionable findings, 32 targeted tests passed.
- [x] Clean source/wheel build, artifact-exclusion inspection and offline installed-module checks.
- [x] Publish [PR #7](https://github.com/ulukayalperen7/HARNS/pull/7).

Integration gate: successful CI on the exact PR head before the authorized merge.
