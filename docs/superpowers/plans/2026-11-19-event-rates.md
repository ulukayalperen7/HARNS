# Explicit Event Rates Implementation Plan

> **For agentic workers:** Execute inline with TDD and one fresh whole-branch review.

**Goal:** Expose unambiguous backend-computed success/false-positive rates.
**Architecture:** Current pure summaries plus versioned stored source contracts and stable view replay.
**Tech Stack:** Existing Python/Decimal/repository ports; no dependency changes.
**Spec:** docs/superpowers/specs/2026-11-19-event-rates-design.md

## Review focus
Incomplete windows cannot count as failures or shrink a rate denominator incorrectly.
Positive return cannot stand in for full gap/pattern success. Original package/dictionary
refs must replay unchanged. No hypothetical probability or stronger assessment is created.

### Task 1: Rates and views
**Files:** analytics/catchup.py, analytics/weekday.py, application/research.py,
application/weekday_research.py, application/report_package.py, related tests/docs.
- [x] Counterexample and incomplete sample tests RED/GREEN; current canonical field names.
- [x] Publish current source versions; preserve original-version views and actual package replay.
- [x] Add mandatory lower-touch combined cohorts to analytics/technical_events.py and
  application/technical_event_research.py; parity/unknown/pivot tests RED/GREEN.
- [x] Full PG/lint/types, clean archive/installed wheel, real30-stock proof and fresh review.
- [x] Commit/push, six current-head checks and authorized merge (PR36).
