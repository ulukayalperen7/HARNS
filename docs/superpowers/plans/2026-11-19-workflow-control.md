# Workflow Control Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline, TDD and one fresh whole-branch review.

**Goal:** Enforce pinned tool order and exercise it on real retained context admission.
**Architecture:** In-process controller; trusted handlers; immutable bounded artifacts.
**Tech Stack:** Existing Python and artifact ports; no dependency changes.
**Spec:** docs/superpowers/specs/2026-11-19-workflow-control-design.md

## Global constraints
64KiB parameter objects;256KiB outputs;32 steps; no raw source text in summaries.
No source approval inference, persistence/MCP completion claim or changed financial calculations.

## Review focus
Reentrant callbacks cannot advance the same controller. Caller-owned data cannot mutate plans.
Invalid refs are rejected before reads. Failure messages cannot expose source secrets.
Retries cannot repeat side effects. Genuine unapproved context must stop at admission.

### Task 1: Controller
**Files:** src/harns/application/workflows.py; tests/test_workflows.py.
**Interfaces:** WorkflowStep(tool,version,parameters:bytes), ToolOutcome(artifact,gate,reason),
WorkflowController(steps,handlers,artifacts).execute(tool,parameters)->StepReceipt;
cancel(); publish()->ArtifactRef; immutable receipts and status properties.
- [x] Write ordering/pinning/retry/gate/failure/cancel/integrity/bounds/reentry tests; observe RED.
- [x] Implement and run focused tests GREEN. Expected: all new controller cases pass.

### Task 2: Context adapter and CLI
**Files:** application/context_admission.py; interfaces/context_admission.py; interfaces/cli.py;
tests/test_context_admission.py; tests/test_context_admission_cli.py; relevant docs.
**Interfaces:** audit_context(selection:ArtifactRef,artifacts)->ArtifactRef;
load_context_admission(ref,artifacts)->dict. Uses Task1 controller and exact selection loader.
- [x] Write actual source fixture/forgery/read-only/CLI sanitization cases, observe RED then GREEN.
- [x] Execute genuine news/caption proof; approval stays unknown and admission blocked.
- [x] Full PostgreSQL tests, Ruff/types, isolated installed wheel and fresh review; fix regressions RED/GREEN.
- [x] Commit/push, six current-head CI checks and authorized merge.
