# Missing-OHLC Quarantine Implementation Plan

**Goal:** Publish explicit, traceable valid-row derivatives from missing-OHLC rejections.
**Spec:** `docs/superpowers/specs/2026-11-18-price-quarantine-design.md`
**Execution:** Inline test-first with independent final review.

## Constraints

Keep strict acquisition and rejected snapshots; never fill/interpolate prices, splice
sources, grant historical eligibility or silently choose a partial dataset. Dates remain
in the independent scheduled calendar and invalidate affected analysis windows.

## Tasks

- [x] Tests first, then `data/quarantine.py`: row exclusions and counts, malformed/duplicate
  labels, missing fields and valid-row preservation using the existing normalizer.
- [x] Tests first, then `application/quarantine.py`: parent eligibility, hash verification,
  request/unit/currency validation and immutable derived publication. Archive expected
  quote currency and derivation metadata through acquisition/snapshot contracts.
- [x] Tests first, then explicit CLI composition and research derivation evidence/warnings.
- [x] Source feasibility record and operational docs; live parent → derivative → three-stock
  descriptive/strict reports → retry/replay demonstration.
- [x] Full verification and independent review: 195 tests with PostgreSQL 17, lint/format,
  strict types, builds and offline wheel startup. Independent review found no important issue.
- [x] Publish `feature/price-quarantine` and open
  [PR #4](https://github.com/ulukayalperen7/HARNS/pull/4) without merging.
