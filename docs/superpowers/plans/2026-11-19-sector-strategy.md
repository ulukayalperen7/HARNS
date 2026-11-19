# Sector Strategy B Implementation Plan

> **For agentic workers:** Native integration plus independent application worker and
> one fresh whole-branch review. Root owns shared extraction, CLI and documentation.

**Goal:** Stored A-versus-B entry-filter experiment with fixed execution assumptions.
**Architecture:** Shared retained SMA verification, frozen course/peer bindings, pure
entry predicates and existing daily execution engine.
**Tech Stack:** Existing Python/Decimal/MarketCalendar/ArtifactStore/PostgreSQL.
**Spec:** docs/superpowers/specs/2026-11-19-sector-strategy-design.md

## Global constraints

Only entries change. Source exits/costs/stops/periods remain fixed. No silent peer changes,
missing-date bridge, source verification write or historical/classification upgrade.

## Review focus

Bindings match the exact course group and distinct identities. Singletons block rather
than fake a validated zero. Unknown entries retain reasons; exits remain available.
Research metrics ignore future valid peer values. Source A/index report bytes stay stable.

### Task 1: Shared source verification

**Files:** application/backtest_verification.py; modify application/index_research.py
and application/verification.py for the shared finite-Decimal field validator.
**Interfaces:** load_sma_backtest(run_id,artifacts,repository,calendar=...,descriptive=False)
returns (CompletedRun, verified report, SmaBacktestConfig).
- [x] Move exact source reproduction into the shared module; preserve index outputs.
- [x] Run existing source-forgery/mode/calendar/ref/retry tests and actual parity proof.

### Task 2: Stored sector evaluation

**Files:** worker application/sector_research.py, tests/test_sector_research.py.
**Interfaces:** PeerBinding(code:str,snapshot_id:UUID);
SectorBacktestConfig(cohort_ref:ArtifactRef,target_code:str,peers:tuple[PeerBinding,...],entry:SectorEntryConfig);
run_sector_backtest(attempt_id,source_run_id,config,artifacts,repository,calendar=...,descriptive=False).
- [x] Author binding/decision/exit/period/source/retry cases and observe RED.
- [x] Implement the minimal stored filter/engine composition; GREEN.

### Task 3: CLI and actual evidence

**Files:** root interfaces/sector.py, interfaces/cli.py, interfaces/research.py,
tests/test_sector_cli.py and technical/status/development documentation.
- [x] CLI tests RED then bounded metrics/coverage GREEN.
- [x] Actual EREGL/KRDMD proof, independent windows and unchanged source A/index.
- [x] Full PG/lint/types, clean installed package and fresh review.
- [x] Current-head CI and authorized merge.
