# Technical Indicator Study Implementation Plan

> **For agentic workers:** Native integration and one fresh whole-branch review;
> worker owns application/indicator_research.py and tests/test_indicator_research.py only.

**Goal:** Store pinned OHLC/trend evidence for required technical tools.
**Architecture:** Existing source gates, pure calculations, immutable report, thin CLI.
**Tech Stack:** Existing Python/Decimal/ArtifactStore/PostgreSQL/MarketCalendar.
**Spec:** docs/superpowers/specs/2026-11-19-indicator-study-design.md

## Global constraints

Unknown historical availability stays unverified. No intraday/PIT claims, future values,
backdated pivots, missing-bar filling, model calls or source values in Git.

## Review focus

Warm-up is calculated before requested-window filtering. Missing bars reset both indicator
families. Strict gate blocks measurements. Decimal environment cannot alter stored refs.
Same attempt/input replays identically; changed input conflicts. CLI bounds retained data.

### Task 1: Stored indicator evidence

**Files:** analytics/trend.py, application/indicator_research.py, tests/test_trend.py,
tests/test_indicator_research.py; root-owned analytics/indicators.py and
tests/test_indicator_arithmetic.py pin Decimal defaults/range behavior.
**Interfaces:** IndicatorResearchConfig(start,as_of,indicators=IndicatorConfig(),trend=TrendConfig());
run_indicator_study(attempt_id,snapshot_id,config,artifacts,repository,calendar=...,descriptive=False).
- [x] Pure trend authored cases observed RED/GREEN independently.
- [x] Observe workflow missing-feature RED, implement pinned gates/warm-up/window rows.
- [x] Verify null readiness, missing resets, strict/cutoff, hostile arithmetic and retry.

### Task 2: CLI and validation

**Files:** interfaces/indicators.py, cli.py, research.py, tests/test_indicator_cli.py,
relevant technical/status/development documentation.
- [x] CLI tests RED then bounded result composition GREEN.
- [x] Actual private snapshot proof; full PG/lint/types and installed package checks.
- [x] Fresh review, one fix pass, PR/current-head CI and authorized merge.
