# Conversational Studies Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans or superpowers:subagent-driven-development. Follow the checked tasks in order; independent files may proceed in parallel.

**Goal:** Let the local model run one user-configured study per message without weakening financial or Stop/recovery controls.
**Architecture:** Per-turn typed action scope wraps existing durable StudyOperations. Operation receipts are independent of generated prose.
**Tech Stack:** Existing Python/SQLite/PostgreSQL/React/TypeScript/MLX; no added dependencies.
**Spec:** ../specs/2026-11-20-conversational-studies-design.md

## Global Constraints
One study per submitted turn. Server owns submission/operation/attempt identities. Explicit selected source, dates, costs and mode. Fixed technical preset technical-catalog:1. Four calls/three model turns. No new MCP tools/schema/dependencies.

## Review Focus
- Stop racing with durable dispatch must not start a cancelled study.
- Stop/error/queue overflow must preserve registered operation receipts.
- Model calls cannot replace pinned settings or use an unselected source.
- Repeated calls with different provider IDs must reuse the same operation.
- Navigation/new chat must not attach receipts to the wrong turn.

### Task 1 — Per-turn scope and durable admission
Files: new application/chat_studies.py, study_operations.py; tests/test_chat_studies.py, test_study_operations.py.
- [x] Write failing tests for scope parsing/selection/preset, repeated operation and guarded Stop.
- [x] Run focused pytest and observe expected failures.
- [x] Implement ChatStudyScope tools/context/dispatch and factory; add dispatch_guard to execute around durable signal only.
- [x] Run focused tests then commit cohesive application behavior.

### Task 2 — Bounded model loop and independent receipts
Files: application/local_chat.py, chat_sessions.py; test_local_chat.py, test_chat_sessions.py and focused new tests.
- [x] Write failing tests for relevant tool schemas, capability catalog, exact empty action arguments and full-batch rejection.
- [x] Implement optional per-chat study_factory(study, selection, cancellation, emit), get_capabilities and scoped dispatch.
- [x] Add ChatCancellation.dispatch guard and independent bounded latest operation receipts in ChatSessions.read; test Stop/error/queue overflow.
- [x] Preserve completed text history and existing loop budgets; run all local-chat/session tests.

### Task 3 — Native bridge and UI
Files: interfaces/desktop_api.py; UI desktop.ts, chat-panel.tsx, focused chat-study settings/cards helpers/components, App/local-research props only if needed.
- [x] Connect factory to StudyOperations and compact actual inspect_run projection; add bridge integration tests with real SQLite.
- [x] Add failing reducer/scope/identity tests, then compact explicit Analysis controls and operation cards.
- [x] Freeze per-turn scope/origin, reset permission after submit, preserve receipts independently of Stop/done; refresh History on entry.
- [x] Run UI tests/build/lint and core bridge tests.

### Task 4 — Review and acceptance
- [x] Independent code review; fix concrete issues with regression tests.
- [x] Full core SQLite/PostgreSQL tests, Ruff/mypy; full UI and desktop tests.
- [x] Scripted and actual local-model native study/Stop/recovery checks; rebuild package and verify frozen MCP/startup.
- [x] Update owning docs/PRODUCT_TODO with actual evidence and limits; commit locally.
- [ ] Publish PR and merge its exact green CI head under existing authorization.

Local/native/package verification is complete. GitHub publication and exact-head CI/merge are tracked by the feature branch/PR.
