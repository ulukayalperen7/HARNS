# Macro Context Implementation Plan

> **For agentic workers:** Native TDD plus one fresh whole-branch review; context parser
> worker owns only its five new domain/data/application/test files.

**Goal:** Select retained FX context under explicit temporal assumptions and ingest context claims.
**Architecture:** Shared read-only verification, application selection/report, thin CLI.
**Tech Stack:** Existing Python/Decimal/ArtifactStore only.
**Spec:** docs/superpowers/specs/2026-11-19-macro-context-design.md

## Global constraints

No inferred publication/vintage/approval or source authenticity; no future values.
No unrequested model/desktop/dependency/SQL changes; existing report bytes preserved.

## Review focus

- Missing/corrupt/forged retained source chains fail without verification writes.
- Duplicate dates and contradictory unavailable/selected dates are explicit errors.
- Strict/future values excluded; aware cutoff/assumed clock and source unit enforced.
- Source text never executed/trusted as instructions; cue timing/order kept explicit.
- Bounded local input and sanitized operational failures without source/path leakage.

### Task 1: FX verification and context

**Files:** application/verification.py, issuer_transcription.py, macro.py,
application/macro_context.py; tests/test_macro_context.py, test_macro_verification.py.
- [x] Write source/selection/summary tests and observe RED.
- [x] Implement shared read-only replay, selection and fixed summaries; observe GREEN.
- [ ] Verify issuer baseline and source artifacts unchanged.

### Task 2: Context claims and CLI

**Files:** worker-owned domain/context.py,data/transcripts.py,application/context.py,
tests/test_context.py,test_context_import.py; root-owned interfaces/context.py,
interfaces/macro.py,interfaces/cli.py and CLI tests/docs.
- [x] Integrate worker's47 RED/GREEN parser/import tests; review contract.
- [x] Write bounded CLI tests and implement after observed RED.
- [ ] Full tests/lint/types; actual-source and installed package proofs.
- [ ] Fresh review, one fix pass, PR/current-head CI/authorized merge.
