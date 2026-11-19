# Daily Execution Engine Implementation Plan

> **For agentic workers:** Independent pure-engine worker with native integration and
> one fresh whole-branch review; ownership is domain/strategies.py, analytics/backtest.py
> and their two authored test files only.

**Goal:** Hand-verified next-open execution, cash accounting, stops and risk metrics.
**Architecture:** Frozen domain contracts and a provider-independent pure evaluator.
**Tech Stack:** Existing Python/Decimal/PriceBar.
**Spec:** docs/superpowers/specs/2026-11-19-daily-backtest-design.md

## Global constraints

All costs/capital/stops explicit. No same-close fill, missing-session compression,
future leakage, leverage, fabricated terminal sale or claim of verified executability.

## Review focus

Affordable sizing includes actual entry fees. Stops respect opening gaps. Close-derived
orders wait until next scheduled open. Missing data fails incomplete. Terminal holdings
retain unrealized P&L; drawdown includes initial capital. Future/default Decimal changes
cannot affect results.

### Task 1: Pure execution and accounting

**Files:** domain/strategies.py, analytics/backtest.py, tests/test_strategies.py,
tests/test_backtest.py.
**Interfaces:** DailyBacktestConfig(start,as_of,initial_cash,commission_bps,slippage_bps,stop_loss_fraction),
CloseSignal(enter=False,exit=False), DailyBacktestResult; run_daily_backtest(bars,signals,sessions,config)
and run_buy_and_hold(bars,sessions,config) return DailyBacktestResult.
- [x] Observe authored next-open/fees/slippage/stops/terminal/missing/risk tests RED.
- [x] Implement minimal engine, fixed arithmetic, complete ledger and benchmark; GREEN.
- [x] Root integrates focused checks and fresh review before committing.

### Task 2: Integration milestone

- [x] Document exact API, assumptions and hand-checked results.
- [ ] Full PG/lint/types, clean package verification, current-head CI and authorized merge.

Rule generation, retained application workflows, chronological OOS and A–E evidence
filters require a subsequent explicit plan; engine-only output does not complete backtests.
