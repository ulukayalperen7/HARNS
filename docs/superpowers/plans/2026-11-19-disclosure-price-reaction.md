# Disclosure Price Reaction Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for native implementation,
> with test-first verification and one fresh whole-branch reviewer.

**Goal:** Measure cutoff-controlled post-disclosure horizon returns against benchmark/peers.
**Architecture:** Pure analytics over explicit session closes and versioned event inputs.
**Tech Stack:** Existing Python 3.13, Decimal, dataclasses, pytest, Ruff, mypy.
**Spec:** `docs/superpowers/specs/2026-11-19-disclosure-price-reaction-design.md`.

## Global Constraints

- No CLI, provider, SQL, dependency or fundamental-ratio change.
- Unknown publication/availability or false event eligibility produces no measurement.
- Aware cutoff and explicit close grid; no future-price dependence or silent peer shrinkage.
- Horizon differences are not CAR or causal effects; input provenance remains external.

## Review Focus

- Intraday/after-close/exact-close/holiday anchors and absent baseline.
- UTC equivalence, DST folds and incomplete cutoff-day closes.
- Missing intermediate stock, benchmark or fixed-peer prices.
- Future prices/events, including invalid future values, cannot change earlier outcomes.
- Unsupported inputs, Decimal context, duplicate event and peer identities.

### Task 1: Pure calculator and authored boundary tests

**Files:** Create `src/harns/analytics/disclosure.py`, `tests/test_disclosure.py`.
**Interfaces:** Frozen SessionClose, DisclosureEvent, DisclosureReactionConfig;
`analyze_disclosure_reactions(prices, sessions, disclosures, config)` returns event outcomes.

- [x] Write tests: hand-priced stock 100→110, benchmark 200→210, peers 50→50 and
  80→88 produce returns .10/.05/.05 and differences .05/.05 at horizon 1.
- [x] Observe RED, implement minimal contracts/calculator and observe GREEN.
- [x] Test exclusions, gap alignment, horizon completion, time boundaries/UTC/DST,
  fixed peers, duplicate identities and context/future invariance; RED→GREEN as needed.
- [x] Full isolated PostgreSQL suite, Ruff lint/format and strict uncached mypy.
- [x] Update owning docs; commit cohesive calculator/tests/docs.

### Task 2: Review, package and integration

- [x] Fresh independent whole-branch review; one justified fix pass with RED→GREEN.
- [x] Clean tracked-source wheel/sdist and offline installed calculator proof.
- Integration gate: push feature branch, create PR, verify current-head CI, merge through GitHub and
  fast-forward local main under the user's existing authorization.
