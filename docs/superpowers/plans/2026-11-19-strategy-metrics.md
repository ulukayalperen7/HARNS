# Strategy Metrics Implementation Plan

> **For agentic workers:** Use executing-plans inline, TDD and one fresh whole-branch review.

**Goal:** Add explicit risk/closed-trade metrics to reproduced fixed backtests.
**Architecture:** Pure financial arithmetic, read-only source reproduction and separate reports.
**Tech Stack:** Existing Python/Decimal and artifact/repository ports; no new dependencies.
**Spec:** docs/superpowers/specs/2026-11-19-strategy-metrics-design.md

## Review focus
Do not invent risk-free returns or subtract costs twice. Include first mark costs in
daily returns and drawdown. Zero-variance/no-loss samples cannot become infinite ratios.
Incomplete/forged sources cannot produce valid metrics. Do not claim annualization is
valid under arbitrary serial dependence. Preserve the complete source reproduction chain.

### Task 1: Pure metrics
**Files:** analytics/performance.py; tests/test_performance.py.
**Interfaces:** PerformanceConfig, PerformanceInput, measure_performance -> PerformanceResult.
- [x] Hand-computed daily path, drawdown, differential Sharpe, trade factor, null/validation
  and Decimal-isolation cases RED/GREEN.

### Task 2: Reproduced stored metrics
**Files:** application/macro_verification.py; application/performance_research.py;
interfaces/research.py; interfaces/cli.py; tests/test_performance_research.py; docs.
**Interface:** run_performance(attempt_id,source_run_id,config,artifacts,repository,
calendar,descriptive=False)->CompletedRun; load_macro_backtest mirrors A/B/C verification.
- [x] Source reproduction, forged/blocked/retry/replay and CLI cases RED/GREEN.
- [x] Actual retained A/B/C/D proof; no private values in Git.
- [x] Full PG/lint/types, clean archive/installed wheel, fresh review and verified fixes.
- [ ] Commit/push, six current-head CI checks and authorized merge.
