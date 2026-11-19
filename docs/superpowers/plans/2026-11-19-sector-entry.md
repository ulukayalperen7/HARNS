# Sector Entry Filter Implementation Plan

> **For agentic workers:** Independent analytics worker owns only sector_filter.py and
> its authored test file; root integrates source bindings after a fresh review.

**Goal:** Causal, explicit peer-relative entry decisions for Strategy B.
**Architecture:** Pure Decimal predicate over close mappings and scheduled decisions.
**Tech Stack:** Existing Python/Decimal/date contracts.
**Spec:** docs/superpowers/specs/2026-11-19-sector-entry-design.md

## Global constraints

No silent peer substitution/merging, missing-session bridging, future input use, source
eligibility upgrade or strong investment conclusion. Exits are outside this entry predicate.

## Review focus

Strict-positive peer median and negative lag gap are separate conditions. Full lookback
coverage is required. Empty/single-peer groups are explicit. Permuting peer inputs cannot
alter results. Hostile arithmetic settings and future contents cannot alter earlier output.

### Task 1: Pure entry decisions

**Files:** analytics/sector_filter.py, tests/test_sector_filter.py.
**Interfaces:** SectorEntryConfig(lookback:int,minimum_lag:Decimal);
evaluate_sector_entries(target,peers,sessions,decision_days,as_of,config) returns frozen decisions.
- [x] Write hand-checked pass/fail/missing/singleton/future/context tests, observe RED.
- [x] Implement minimum fixed-context predicate and diagnostics; observe GREEN.
- [x] Root verifies and reviews before source/application integration.

### Task 2: Strategy integration

Pin course/target/peer snapshots, preserve technical exits, retain all per-entry evidence
and evaluate independent full/research/OOS Strategy B runs under identical execution costs.
This requires a separate explicit source-binding/application plan.
