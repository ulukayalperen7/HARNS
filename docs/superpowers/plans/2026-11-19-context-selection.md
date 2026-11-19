# Context Selection Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline and one fresh whole-branch review.

**Goal:** Read-only source reproduction and bounded temporal observed-context selection.
**Architecture:** Reuse existing parsers/import contract, strict references and immutable artifacts.
**Tech Stack:** Existing Python/date/Decimal APIs; no new dependency.
**Spec:** docs/superpowers/specs/2026-11-19-context-selection-design.md

## Review focus

No fake approval or publication inference. Relative cue times cannot become availability.
Future/unavailable sources cannot leak selected text; all source refs are reproduced.
Budget counts preserve whole claims and original refs. Source text cannot change policy.
Replay performs no source writes; arbitrary metadata/cue/approval forgery fails.

### Task 1: Context source reproduction
**Files:** application/context.py; tests/test_context_verification.py.
**Interface:** load_context(manifest:bytes,artifacts)->ContextImport.
- [x] News/speech/read-only/forgery/bounds cases RED then GREEN.

### Task 2: Observed selection and CLI
**Files:** application/context_selection.py, interfaces/context_selection.py, CLI routing,
tests/test_context_selection.py and tests/test_context_selection_cli.py.
**Interfaces:** ContextSelectionConfig(as_of,terms,max_items,max_text_bytes);
build_context_selection(index,config,artifacts,descriptive_observed=False)->publication;
load_context_selection(ref,artifacts)->report.
- [x] Time/strict/approval/budget/order/injection/whole-item/replay cases RED then GREEN.
- [x] Bounded index/CLI output/error cases RED then GREEN.

### Task 3: Actual proof and integration
- [x] Genuine retained news/caption proof with unverified approval; retry/read-only replay.
- [x] Full PG/lint/types, clean archive/installed package and fresh review with verified fixes.
- [ ] Current-head CI and authorized merge; technical/status/development docs updated.

Ruling: cue identifiers stay in source reports and selection rows use source-report/ordinal
locators. This bounds output without truncating source data; resolving an ID reads the
original report. The large-ID replay regression verifies preservation.
