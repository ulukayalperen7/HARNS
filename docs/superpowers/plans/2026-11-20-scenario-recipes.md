# Controlled Scenario Recipes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans or subagent-driven-development task-by-task.

**Goal:** Run fixed, source-pinned retained-scenario reviews through HARNS controls.
**Architecture:** A bounded scenario reproduction registry feeds controlled tools and
the existing durable lifecycle. No financial calculator changes or new dependencies.
**Tech Stack:** Python3.13, existing artifacts/PostgreSQL/workflow controller, pytest.
**Spec:** `docs/superpowers/specs/2026-11-20-scenario-recipes-design.md`

## Global Constraints

- Supported kinds and exact cutoff types follow the spec; source16MiB, tool output256KiB.
- No network/model/MCP, source approval, arbitrary tool registration or public role strings.
- Existing financial publications and lifecycle rules1 remain immutable.

## Review Focus

- Strict and descriptive modes differ across scenario publishers; no fallback admission.
- Unknown/nested/custom parameters cannot silently become constructor defaults.
- Concurrent equivalent retries must preserve winning commands/timestamps.
- Corruption is operational failure, not a fabricated data-quality assessment.
- Candidate references cannot be presented as committed or historically eligible evidence.

### Task 1: Exact scenario source registry

**Files:** `application/scenario_sources.py`, `tests/test_scenario_sources.py`.
**Interfaces:** `read_scenario_source(kind, source_run_id, as_of, descriptive, artifacts,
repository, *, calendar)` checks pinned source metadata; `reproduce_scenario_source`
with the same signature returns `(CompletedRun, dict)` after exact read-only reproduction.

- [ ] Write/run failing tests for all five kinds and mode/cutoff/version/forgery cases.
- [ ] Implement explicit stored-config reconstruction, including nested technical configs
  and independently reconstructed issuer bindings; reject unsupported contracts.
- [ ] Run focused tests, Ruff/types and record results.

### Task 2: Controlled recipe and durable resume

**Files:** `application/scenario_recipes.py`, creation lookup in `storage/lifecycle.py`,
`interfaces/scenario_recipes.py`, CLI composition; corresponding tests/docs.
**Interfaces:** Immutable `ScenarioRequest`; `review_scenario(attempt_id, request, artifacts,
research, lifecycle, *, calendar)` returns a durable HarnessRun; `inspect_scenario_review`
returns verified header, receipts and references without executing tools.

- [ ] Write/run failing tests for fixed order, quality stop, conservative assessment,
  safe retry/conflict/cancellation and source corruption.
- [ ] Add creation-attempt lookup without changing lifecycle rule semantics; implement
  trusted recipe tools, derived stage IDs and resumable transitions.
- [ ] Add read-only inspection and bounded CLI; test missing/malformed inputs and errors.
- [ ] Run PostgreSQL/full checks and actual ten-source rehearsal; verify archive/wheel.
- [ ] Independent whole-branch review, material regression fixes, CI and authorized merge.
