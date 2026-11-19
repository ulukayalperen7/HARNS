# Issuer Transcription Import Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans with TDD and one fresh
> whole-branch review before authorized PR integration.

**Goal:** Publish transcribed issuer evidence through an offline CLI.
**Architecture:** Strict application JSON import composes existing typed analytics;
interface owns bounded local file reads and sanitized failures.
**Tech Stack:** Existing Python/json/Decimal/dataclasses/pytest only.
**Spec:** docs/superpowers/specs/2026-11-19-issuer-transcription-import-design.md

## Global constraints

Exact typed schema; no inferred financial/time metadata; no runtime dependencies.
Retain original transcription and source hashes; no paths or actual financial data in Git.

## Review focus

- Wrong/duplicate/unused source bytes and digest linkage fail.
- Nonstring numbers, booleans, duplicate/extra keys and malformed nested shapes fail.
- No publication eligibility promotion or changes to the existing ratios.
- Stable hashes across input paths, source order and Decimal capitalization.
- Bounded reads and sanitized errors without database/network access.

### Task 1: Application import

**Files:** application/issuer_transcription.py; tests/test_issuer_transcription.py.
**Interface:** import_issuer_transcription(payload: bytes, sources: tuple[bytes, ...],
artifacts: ArtifactStore) -> IssuerTranscriptionImport; to_dict() returns versioned manifest.
- [x] Author strict-input/hash/reproducibility tests, run and observe RED.
- [x] Implement parser and source binding, then observe GREEN and full suite.
- [x] Commit cohesive application change.

### Task 2: CLI and docs

**Files:** interfaces/issuer_metrics.py, interfaces/cli.py,
tests/test_issuer_transcription_cli.py; owning README/issuer/architecture/development docs.
**Interface:** run_import(arguments: argparse.Namespace) -> int consumes Task 1.
- [x] Author actual CLI success/secret-safe/oversize tests, observe RED.
- [x] Compose bounded local input and publication, observe GREEN.
- [x] Verify full PG suite, Ruff, mypy; private two-source probe; clean installed wheel.
- [x] Fresh independent review; one RED/GREEN fix pass for important findings.
- [ ] Commit/push PR, verify current-head CI, merge and fast-forward main.
