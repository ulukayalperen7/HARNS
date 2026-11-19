# Disclosure Issuer Evidence Implementation Plan

> **For agentic workers:** superpowers:executing-plans, TDD, one fresh whole-branch review.

**Goal:** Attach explicitly bound issuer evidence to disclosure price reports safely.
**Architecture:** Read-only replay verification, optional evidence policy, CLI composition.
**Tech Stack:** Existing Python/Decimal/json/ArtifactStore/pytest.
**Spec:** docs/superpowers/specs/2026-11-19-disclosure-issuer-evidence-design.md

## Global constraints

No inferred source availability, identities, accounting comparability or eligibility.
No changed baseline workflow bytes, runtime dependencies, SQL or KAP schemas.

## Review focus

- Forged report results/flags/counts or missing source chain cannot enter a run.
- Strict/future source observations are reference-only, without financial values.
- Bindings select one run disclosure and exactly their declared issuer.
- Same-attempt binding changes conflict; replay survives original source removal.
- CLI manifests are bounded and failures omit paths/source data.

### Task 1: Read-only issuer import verification

**Files:** application/issuer_transcription.py; tests/test_issuer_evidence.py.
**Interface:** load_issuer_transcription(manifest: bytes, artifacts: ArtifactStore)
returns tuple[IssuerTranscriptionImport, dict] after exact replay validation.
- [x] Author provenance/forgery/no-write tests, observe RED.
- [x] Implement strict manifest parse and read-only replay; observe GREEN.
- [x] Full tests/lint/types and cohesive commit.

### Task 2: Workflow and CLI attachment

**Files:** application/disclosure_issuer.py, application/disclosure_research.py,
interfaces/disclosure_research.py, interfaces/cli.py; tests/test_disclosure_issuer.py;
owning issuer/research/architecture/development/roadmap docs.
**Interface:** IssuerEvidenceBinding(disclosure_id, issuer_ref, assumed_available_at, manifest)
and optional tuple issuer_evidence passed to run_disclosure_reaction.
- [x] Author baseline/eligibility/identity/retry/CLI tests, observe RED.
- [x] Implement evidence-only policy and optional report fields; observe GREEN.
- [x] Full PG suite/Ruff/mypy; private probe, installed wheel proof, docs.
- [x] Fresh independent review and one RED/GREEN fix pass.
- Integration gate: authorized PR/current-head CI/merge/main fast-forward.
