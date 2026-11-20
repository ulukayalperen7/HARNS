# Durable Study Operations Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans. Preserve file ownership and review each tested deliverable.

**Goal:** Recover the exact research operation after restart or uncertain acknowledgement without duplicate publication.
**Architecture:** Immutable application request records and dispatch/cancel signals; additive SQLite/PostgreSQL adapters; existing idempotent financial handlers; typed native recovery UI.
**Tech Stack:** Python3.13, SQLite/PostgreSQL, React/TypeScript, existing pywebview bridge.
**Spec:** ../specs/2026-11-20-durable-study-operations-design.md

## Global constraints

- Preserve existing sqlite.sql bytes, source admission, financial policy and terminal lifecycle states.
- No new dependencies, scheduler, model financial tools, transcript persistence or MCP tool expansion.
- Bound JSON to64KiB; UUIDs are nonzero; origin keys are exact; pages contain at most50 operations.
- Calculations run outside short metadata transactions; uncertain dispatch is never called a live worker.

## Review focus

- Registration acknowledgement lost: reopen exposes the same server identity and pinned inputs.
- Financial publication precedes terminal lifecycle acknowledgement: expose both without resurrection.
- Cancellation races dispatch: exactly one durable signal wins.
- Source/recipe/calendar changes: retained request stays immutable and execution fails explicitly.
- Navigation/restart/lost responses: known receipts survive and do not attach to a new conversation.

## Tasks

- [x] Define immutable StudyOperation/OperationSignal/OperationReceipt and repository/receipt lookup protocols in application/operation_records.py; test strict bindings and serialization.
- [x] Add storage/operations.sql, sqlite_operations.sql, postgres_operations.py, sqlite_operations.py; extend ordered migrations and financial receipt lookup in existing research stores. Test the same contract, races and populated SQLite upgrade.
- [x] Implement application/study_operations.py registration, pinned configuration validation, cancellation, authoritative inspection and idempotent execution using existing recipes. Test every crash boundary and terminal/publication race.
- [x] Connect interfaces/desktop_api.py with five typed bounded methods, preserving seven external MCP tools and read-only chat. Test envelope/schema/identity/limits and shared source gates.
- [x] Update HARNS-UI typed bridge and research forms/history with durable registration, exact resume, status reconciliation and paged recovery rows. Test uncertain acknowledgement and stale-conversation isolation.
- [x] Review all changes, run targeted/full SQLite+PostgreSQL and frontend/host checks, then build and demonstrate native restart recovery. Update PRODUCT_TODO only with actual acceptance evidence.

Delivery uses a feature PR and exact-head green-CI merge; GitHub retains its publication status.
