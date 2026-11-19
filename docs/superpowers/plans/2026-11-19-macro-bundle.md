# Macro Bundle Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline with one fresh branch review.

**Goal:** Combine verified FX/policy/CPI context without silently dropping required evidence.
**Architecture:** Read-only context loaders, immutable bundle publication and bounded CLI.
**Tech Stack:** Existing Python/date/ArtifactStore; no new dependency.
**Spec:** docs/superpowers/specs/2026-11-19-macro-bundle-design.md

## Review focus

No mixed cutoffs/modes/windows. One missing component cannot become complete context.
Stale FX is unavailable, effective policy persistence is preserved, and CPI cannot bypass
its own gates. Source and bundle forgery fail with no source writes. No full-history claim.

### Task 1: Application composition

**Files:** application/macro_bundle.py; tests/test_macro_bundle.py.
**Interfaces:** build_macro_bundle(fx_ref,policy_ref,inflation_ref,max_fx_age_days,artifacts)
->MacroBundlePublication; load_macro_bundle(ref,artifacts)->report.
- [x] All-present/strict/missing/stale/mismatch/source-forgery/replay tests RED then GREEN.

### Task 2: CLI and actual evidence

**Files:** interfaces/macro_bundle.py, interfaces/cli.py, tests/test_macro_bundle_cli.py;
macro/architecture/development/status documentation.
- [x] Bounded reference/summary/error tests RED then GREEN.
- [x] Actual source composition, missing-CPI diagnostic, retry/read-only replay and installed parity.
- [x] Full PG/lint/types, clean archive/package and fresh review.
- [ ] Current-head CI and authorized merge.

Ruling: source-loader size checks belong to this boundary because bundle verification
invokes those readers. The eight read-guard regressions cover both FX and policy contexts,
indexes and source capture/report refs; source capture caps follow the existing parsers.
