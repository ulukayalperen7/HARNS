# Course Question Contracts Implementation Plan

> **For agentic workers:** Execute inline with TDD and one fresh whole-branch review.

**Goal:** Freeze five question definitions and expose both real catch-up references explicitly.
**Architecture:** One pure calculator with a named reference and versioned stored report readers.
**Tech Stack:** Existing Python/Decimal/CLI/repository ports; dependencies unchanged.
**Spec:** docs/superpowers/specs/2026-11-19-course-question-contracts-design.md

## Global constraints
Reference choices other_peers/selected_group; default other_peers. Keep stored3/4 views
and dictionary bytes stable. No source/candidate eligibility upgrade or trading-rule changes.

## Review focus
Use one reference consistently for ranking, event selection, forward and extended windows.
An inclusive negative median must not pass a positive-sector gate. Source5 views must not
claim the excluded-target definition. Retained packages must replay unchanged.

### Task 1: Contract, calculation and stored command
**Files:** analytics/catchup.py; application/research.py; application/report_package.py;
interfaces/cli.py,research.py; tests/test_catchup.py,test_research.py,test_report_package.py,
test_postgres.py; docs/COURSE_QUESTION_CONTRACTS.md and related research/status docs.
**Interfaces:** CatchUpConfig(..., reference:str="other_peers"); RelativeRank.reference_return.
- [x] RED/GREEN unequal-median, forward/closure, strength-gate and invalid-reference cases.
- [x] RED/GREEN stored source5, CLI reference/retry and explicit package view; retain3/4 readers.
- [x] Full PG/lint/types, actual retail replay, stored-package replay and fresh review.
- [ ] Commit/push, six current-head checks and authorized merge.
