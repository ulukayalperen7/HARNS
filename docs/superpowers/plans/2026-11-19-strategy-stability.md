# Strategy Stability Implementation Plan

> **For agentic workers:** Execute inline with TDD and one fresh whole-branch review.

**Goal:** Publish bounded dependence-aware mean diagnostics and past-only benchmark comparisons.
**Architecture:** Pure Decimal summaries over exactly reproduced retained performance reports.
**Tech Stack:** Existing Python/ports/CLI; no dependency changes.
**Spec:** docs/superpowers/specs/2026-11-19-strategy-stability-design.md

## Global constraints
16MiB source;2MiB output;10000 observations;max_lag0..250;lookback1..252.
No source eligibility upgrade, strategy mutation, p-value, automatic bandwidth or inference certification.

## Review focus
Forged performance scalars/identities must fail before writes. An unavailable strategy must
not acquire benchmark results. Missing/short windows do not produce false certainty.
Future returns cannot affect prior classification. Nonconsecutive groups get no HAC interval.

### Task 1: Pure diagnostics and stored command
**Files:** analytics/stability.py; application/stability_research.py; interfaces/cli.py;
interfaces/research.py; tests/test_stability.py; tests/test_stability_research.py;
tests/test_postgres.py; docs/STRATEGY_STABILITY.md; related status/development docs.
**Interfaces:** StabilityConfig(max_lag:int, lookback:int); hac_mean(returns, max_lag);
measure_stability(strategy, benchmark, config); run_stability(attempt_id, source_run_id,
config, artifacts, repository, *, calendar, descriptive=False)->CompletedRun.
- [x] RED/GREEN hand-computed HAC, zero/short/invalid inputs, paired difference and future-independence tests.
- [x] RED/GREEN read-only source reproduction, A–D/strict/forged/mode/retry and PG CLI tests.
- [x] Full PG/lint/types, actual30-stock proof, clean archive/installed wheel and fresh review.
- [ ] Commit/push, six current-head checks and authorized merge.
