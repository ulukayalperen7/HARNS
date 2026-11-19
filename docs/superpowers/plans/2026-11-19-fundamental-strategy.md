# Fundamental Strategy C Implementation Plan

**Spec:** docs/superpowers/specs/2026-11-19-fundamental-strategy-design.md
**Goal:** Stored source-bound B-to-C comparison with temporal fundamental admission.
**Files:** application/sector_verification.py, application/fundamental_research.py,
application/run_verification.py, interfaces/fundamental.py, associated tests. Shared
SMA verification, CLI routing and technical/status/development docs change only as needed.

## Review focus

No source verification metadata writes; nested forgery/mode/calendar/identity mismatch
must fail. Release assumptions cannot upgrade eligibility. No partial-unknown selection
bias. No-entry windows cannot bypass missing fundamental evidence. Preserve exits, costs,
flat-window independence, raw sources and B bytes. No provider/model calls on replay.

### Task 1: Read-only source composition

- [x] Share the existing reproduced-run repository guard and verify supported B sources.
- [x] Source forgery/mode/calendar/ref and write-count tests RED then GREEN.

### Task 2: Temporal C simulation

- [x] Authored all-pass/all-fail/missing/unknown/timing/partition tests RED then GREEN.
- [x] Implement explicit manifest bindings, per-close admission and retained C comparison.
- [x] Bounded CLI and validation tests RED then GREEN.

### Task 3: Evidence and integration

- [x] Actual missing-source proof, source byte preservation, retry/replay and installed parity.
- [x] Full PG/lint/types, clean package, fresh whole-branch review and verified fixes.
- [ ] Current-head CI and authorized merge.
