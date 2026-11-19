# Technical Events Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline, TDD and one fresh whole-branch review.

**Goal:** Complete technical event families with bounded causal historical measurements.
**Architecture:** Reuse shared indicators and price-research gates; separate signal detection
from forward outcomes; archive explicit sample partitions and uncertainty limitations.
**Tech Stack:** Existing Python/Decimal, artifact store and research repository; no dependencies.
**Spec:** docs/superpowers/specs/2026-11-19-technical-events-design.md

## Review focus
Pivot confirmation cannot be backdated. Missing bars reset state. Research outcomes cannot
use OOS prices. Unknown volume cannot be false. Nonoverlap sensitivity cannot be independence
certification. Endpoint and within-window success must stay distinct.

### Task 1: Causal signals and event evaluation
**Files:** analytics/technical_events.py; tests/test_technical_events.py.
**Interfaces:** TechnicalEventConfig(start,split,as_of,indicators,trend,horizons,
high_volume_ratio,min_sample,persistence); analyze_technical_events(bars,sessions,config).
- [x] Hand-derived families, causal prefixes, missing gaps, outcome/split/overlap cases RED/GREEN.
- [x] Validate configuration and isolate Decimal context; all focused tests pass.

### Task 2: Stored study and verification
**Files:** application/technical_event_research.py; interfaces/research.py; interfaces/cli.py;
tests/test_technical_event_research.py; docs.
**Interface:** run_technical_events(attempt_id,snapshot_id,config,artifacts,repository,
calendar,descriptive=False)->CompletedRun.
- [x] Strict/descriptive/retry/replay/source semantics tests RED/GREEN; CLI routing works.
- [x] Actual retained stock proof, sample counts and immutable replay; no generated values in Git.
- [x] Full PostgreSQL checks, types/lint, clean archive/installed package, fresh review.
- [ ] Commit/push, six current-head CI checks and authorized merge.
