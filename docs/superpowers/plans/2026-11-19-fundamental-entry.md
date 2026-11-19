# Fundamental Entry Implementation Plan

**Goal:** Pure causal fundamental admission before stored C composition.
**Spec:** docs/superpowers/specs/2026-11-19-fundamental-entry-design.md
**Architecture:** Existing typed issuer measurements and guarded ratio/change analytics.
**Files:** src/harns/analytics/fundamental_filter.py, tests/test_fundamental_filter.py;
root maintains technical/status/development documentation.

## Global constraints

No source eligibility upgrade, fabricated availability, cross-vintage splice, stale
fallback, model arithmetic or alteration of A/B execution rules.

## Review focus

Latest release/period partial evidence cannot revive an older passing statement. No
quarter-end-as-publication inference. Future valid source contents do not change past
decisions. Match accounting/measurement bases across both metrics. Strict output stays
unknown. Explicit caller assumptions cannot become verified timestamps.

### Task 1: Authored decisions

- [x] Write hand-checked improvement/failure/strict/missing/stale/future/ambiguity/basis
  tests using real typed measures and observe RED.
- [x] Implement release/config/decision contracts and causal selection/recomputation.
- [x] Prove context-independent arithmetic and GREEN focused suite.

### Task 2: Integration verification

- [x] Full PG/lint/types and clean package verification; update implementation limits.
- [x] One fresh whole-branch review and RED-to-GREEN fixes, if needed.
- [ ] Current-head CI and authorized merge.

Stored source-binding, decision-close clocks and Strategy C simulation remain explicitly
pending after this prerequisite; do not label this module a completed C backtest.
