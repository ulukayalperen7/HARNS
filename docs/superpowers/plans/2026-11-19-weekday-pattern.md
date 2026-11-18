# Weekday Pattern Implementation Plan

**Goal:** Testable Scenario 2 measurements without outcome-conditioned event selection.
**Architecture:** Pure Decimal calculator; pinned prices and independent scheduled grid.
**Tech stack:** Python 3.13, standard library, pytest. No dependency changes.
**Spec:** `docs/superpowers/specs/2026-11-19-weekday-pattern-design.md`.
**Execution:** Native, following the user's instruction to continue autonomously.

## Files and interfaces

- Create `src/harns/analytics/weekday.py`: `WeekdayConfig(start, split, as_of,
  per_side_cost_bps)`, `analyze_weekday(prices, sessions, config)` and frozen result records.
- Create `tests/test_weekday.py`: hand-derived win/loss, split, holiday, gap, partial-week,
  future-invariance, cost, malformed config/input and Decimal-context regressions.
- Update `docs/RESEARCH_AND_BACKTESTING.md`, `docs/DEVELOPMENT.md` and
  `docs/ROADMAP.md` with actual bounded status/results.

## Constraints and review focus

No future outcome in selection; no missing-date compression; no split leakage; no
same-close execution claim; no statistics on incomplete outcomes; no p-value/stability
claim from descriptive averages. Costs must be finite explicit fractions in range.

## Tasks

- [x] Write hand-calculated tests first and verify missing-feature failure.
- [x] Implement fixed Mon–Wed selection and Thu–Fri outcomes, comparable unconditional
  baseline, IS/OOS summaries, dates/reasons and exact cost sensitivity. Run tests.
- [x] Verify malformed inputs, calendar gaps/holidays, future mutations, boundary weeks,
  incomplete outcomes and ambient precision independence with regression tests.
- [x] Update owning docs. Full suite: 213 passed with PostgreSQL 17; lint/format,
  strict mypy and builds pass. Installed module works offline.
- [x] Fresh independent review: 18 targeted tests passed, no important findings.
- [x] Commit/push and open [PR #5](https://github.com/ulukayalperen7/HARNS/pull/5).
  Integration requires successful checks on the exact PR head.
