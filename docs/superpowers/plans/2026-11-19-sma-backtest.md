# Stored SMA Backtest Implementation Plan

> **For agentic workers:** Independent application worker owns application/backtest_research.py
> and tests/test_backtest_research.py only; root owns CLI/docs and final whole-branch review.

**Goal:** Stored technical Strategy A pilot with actual fills and independent OOS partitions.
**Architecture:** Shared price gates, causal SMA evidence, pure daily engine, immutable report.
**Tech Stack:** Existing Python/Decimal/MarketCalendar/ArtifactStore/PostgreSQL.
**Spec:** docs/superpowers/specs/2026-11-19-sma-backtest-design.md

## Global constraints

Costs/capital/periods/split explicit; no universal strategy defaults, source eligibility
upgrade, same-close fills, future leakage, cross-partition holdings or profitability promise.

## Review focus

Crossover needs complete consecutive averages. Warm-up is separate from execution window.
Research and OOS start flat. Future valid bars cannot alter research metrics. Source gates
are checked by cutoff. Benchmark holds without stops. Full ledgers remain artifacts.

### Task 1: Stored partitions

**Files:** application/backtest_research.py, tests/test_backtest_research.py.
**Interfaces:** SmaBacktestConfig(execution:DailyBacktestConfig,split_on:date,fast_period:int,slow_period:int);
run_sma_backtest(attempt_id,snapshot_id,config,artifacts,repository,calendar=...,descriptive=False).
- [x] Author source/partition/crossover/retry tests and observe RED.
- [x] Implement minimal causal signals, per-window gates/strategy/benchmark reports; GREEN.
- [x] Verify source pinning, future/window invariance, strict/missing behavior and arithmetic.

### Task 2: CLI and milestone proof

**Files:** interfaces/backtest.py, cli.py, research.py, tests/test_backtest_cli.py and documentation.
- [x] Author bounded/sanitized CLI checks, observe RED, implement GREEN.
- [x] Private actual snapshot run/retry/replay; independent engine arithmetic fixtures.
- [ ] Full PG/lint/types, clean package, fresh whole-branch review, CI and authorized merge.
