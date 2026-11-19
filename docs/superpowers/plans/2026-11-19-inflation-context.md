# Inflation Context Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline, with one fresh whole-branch review.

**Goal:** Source-verified temporal CPI selection with explicit per-month availability assumptions.
**Architecture:** Existing import reproduction plus bounded indexed selection, no new dependency.
**Tech Stack:** Python dataclasses/date/Decimal, ArtifactStore and existing CLI.
**Spec:** docs/superpowers/specs/2026-11-19-inflation-context-design.md

## Global constraints

No invented release clock, PIT upgrade, revision splice, source mutation or financial advice.

## Review focus

Forged source reports must fail before selection. Omitted clocks remain unknown. Intraday
cutoffs use aware instants; month completion/age use Istanbul dates. Stale active values
must not fall back to older values. Replay performs no source writes or network calls.

### Task 1: Source verification and temporal selection

**Files:** modify application/inflation.py; create application/inflation_context.py,
tests/test_inflation_context.py.
**Interfaces:** load_cbrt_cpi(manifest:bytes,artifacts)->(InflationImport,InflationHistory);
build_inflation_context(index:bytes,config:InflationContextConfig,artifacts,descriptive=False)
->InflationContextPublication; load_inflation_context(ref,artifacts)->report.
- [x] Authored source-forgery/strict/unknown/intraday/completion/stale/replay tests RED.
- [x] Minimal source reproduction and temporal selection GREEN.

### Task 2: CLI and integration

**Files:** interfaces/inflation_context.py, interfaces/cli.py, tests/test_inflation_context_cli.py;
MACRO_CONTEXT/ARCHITECTURE/DEVELOPMENT/IMPLEMENTATION_STATUS documentation.
- [x] Bounded CLI and sanitized-error tests RED then GREEN.
- [x] Actual retained CPI missing-availability proof and offline installed parity.
- [x] Full PG/lint/types, clean archive/package and fresh whole-branch review.
- [ ] Current-head CI and authorized merge.
