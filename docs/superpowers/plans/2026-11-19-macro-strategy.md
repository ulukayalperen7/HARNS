# Macro Strategy D Implementation Plan

> **For agentic workers:** Execute inline with superpowers:executing-plans and one fresh whole-branch review.

**Goal:** Temporal verified macro admission over stored Strategy C, preserving execution.
**Architecture:** Typed pure filter, exact C reproduction, pinned per-decision bundle refs,
existing next-open engine and bounded CLI. No new dependency.
**Spec:** docs/superpowers/specs/2026-11-19-macro-strategy-design.md

## Review focus

No final-cutoff bundle reuse for earlier entries; all binding modes/clocks/policies match.
Incomplete bundles stay unknown, even if a subset passes limits. No-entry C cannot bypass
readiness. Reproduction publishes no source metadata. Exits/costs/stops/windows stay fixed.

### Task 1: Pure macro decisions
**Files:** analytics/macro_filter.py; tests/test_macro_filter.py.
**Interfaces:** MacroEntryConfig(max_fx_spread_fraction,max_cbrt_percent,max_fed_upper_percent,max_cpi_yoy_percent);
MacroEntryEvidence(as_of,usd_buying,usd_selling,eur_buying,eur_selling,cbrt_percent,fed_upper_percent,cpi_yoy_percent);
evaluate_macro_entry(evidence,config,descriptive=False)->MacroEntryDecision.
- [x] Hand-checked threshold/unit/missing/strict/context tests RED then GREEN.

### Task 2: Stored D and CLI
**Files:** application/fundamental_verification.py, application/macro_research.py,
interfaces/macro_strategy.py, CLI/research routing and associated tests.
**Interfaces:** load_fundamental_backtest(...)->(CompletedRun,report,SmaBacktestConfig,FundamentalBacktestConfig);
MacroBundleBinding(session_date,bundle_ref); MacroBacktestConfig(entry,bundles);
run_macro_backtest(attempt_id,source_run_id,config,artifacts,repository,calendar=...,descriptive=False).
- [x] C verification, execution/unknown/timing/policy/no-entry cases RED then GREEN.
- [x] Bounded local index/CLI cases RED then GREEN.

### Task 3: Actual evidence and merge
- [x] Actual blocked C proof, retry/replay/source byte preservation and installed parity.
- [x] Full PG/lint/types, clean package and independent review with verified fixes.
- [x] Current-head CI and authorized merge; technical/status/development docs updated.
