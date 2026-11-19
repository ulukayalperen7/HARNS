# Policy and Inflation Implementation Plan

> **For agentic workers:** Execute native TDD and one fresh whole-branch review;
> the independent CPI worker owns only its five new domain/data/application/test files.

**Goal:** Import official policy/CPI captures and select retained effective policy states.
**Architecture:** Typed domain records, bounded parsers, immutable reports, read-only replay, thin CLI.
**Tech Stack:** Existing Python/Decimal/HTMLParser/ZoneInfo/ArtifactStore.
**Spec:** docs/superpowers/specs/2026-11-19-policy-inflation-design.md

## Global constraints

Unknown publication/vintage/approval remains unknown. Descriptive clocks are assumptions.
No inferred CPI availability, raw index splicing, future values, source files or new dependencies.

## Review focus

Corrupt/forged refs fail read-only replay. Duplicate vintages fail explicitly. Source zones
govern intraday boundaries; DST ambiguity fails. Seed is the latest pre-window state only.
Malformed/oversized captures return controlled errors, not partial trusted histories.

### Task 1: Policy selection

**Files:** application/policy.py, application/policy_context.py, tests/test_policy_context.py;
domain/policy.py, data/policy.py and their authored tests.
**Interfaces:** load_policy(manifest, artifacts) returns (PolicyImport, PolicyHistory);
build_policy_context(index, PolicyContextConfig, artifacts, descriptive=False) returns report/counts.
- [x] Author missing-loader/context cases and observe RED.
- [x] Implement read-only replay and strict/descriptive seed/change selection; observe GREEN.
- [x] Add source-zone, malformed, duplicate, integrity and DST regression checks.

### Task 2: CPI and CLI

**Files:** worker-owned domain/inflation.py, data/inflation.py, application/inflation.py,
tests/test_inflation.py, test_inflation_import.py; root interfaces/policy.py, cli.py,
tests/test_policy_cli.py and documentation.
- [x] CPI worker observes RED then implements strict source-specific percentage history.
- [x] Author CLI checks, observe RED, implement bounded offline import/context commands.
- [x] Genuine private capture proofs, full PG tests/lint/types, clean package verification.
- [ ] Fresh review, one fix pass, PR/current-head CI and authorized merge.
