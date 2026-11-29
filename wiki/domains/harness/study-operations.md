# Durable study operations

FX-stock, disclosure reaction, catch-up, weekday and technical desktop forms register a durable operation before execution.
The server assigns an operation UUID and a separate lifecycle creation-attempt UUID.
A caller submission UUID deduplicates registration; changed kind, canonical request
or origin conflicts. Origin is null or exactly conversation/turn/handoff UUIDs.
The configuration artifact pins the ordered source manifests, request, recipe
name/version/namespace and calendar identity/digest.

## Execution and recovery

SQLite stores immutable operation and signal tables. A single
dispatch-or-cancel signal arbitrates the pre-dispatch race in a short transaction.
Cancellation after dispatch is rejected with instructions to reconcile the same
operation. Text-generation Stop does not roll back or cancel dispatched financial work.

Dispatch does not certify a live worker. An interrupted outcome is labeled
NEEDS_RECONCILIATION. Explicit resume uses the saved server attempt and pinned inputs,
through the existing idempotent study handler. Repeated execution can repeat CPU work
but publishes one retained result for that attempt. No scheduler or automatic restart
execution is installed. Incompatible source, recipe or calendar changes block execution.

The lifecycle run and financial calculation have different IDs and attempt IDs.
Financial attempts derive from the lifecycle run and pinned recipe namespace. A direct
attempt lookup exposes a financial publication committed before lifecycle acknowledgement,
including when the lifecycle independently becomes terminal. Recovery preserves terminal
states and reports retained financial references separately; it never revives a stopped run.
Missing/corrupt evidence retains known identity with explicit UNVERIFIED status.
Completed weekday and technical reports are reproduced with the calendar pinned
to their lifecycle proof. Installing a revised calendar leaves those reports
inspectable. Reproduction still requires the retained inputs and report artifacts.

## Native interface

- `prepare_study_operation`: exact submission_id, kind, request and origin; returns the saved binding without dispatch.
- `execute_study_operation`: exact operation_id; executes/reconciles that binding.
- `get_study_operation`: exact operation_id; reads status and an integrity-checked lifecycle report where available.
- `list_study_operations`: exact offset/limit, at most 50 rows with `metadata_only` and `next_offset`.
  Discovery reads stored operation, lifecycle and financial receipt headers. For a lifecycle
  row it reads the bounded registration envelope to locate the financial attempt. Check status
  verifies the pinned inputs, event history and financial evidence on demand. Refresh preserves
  a known verification failure until an explicit status check succeeds.
- `cancel_study_operation`: exact operation_id; cancels only before the dispatch signal.

The external MCP entry points for FX-stock, catch-up and disclosure reaction use the same durable operation service.
For these tools, the dispatched MCP `attempt_id` becomes the caller submission
UUID. The router reopens the persisted submission, validates the kind and request,
checks the dispatched operation, and matches its saved creation-attempt and
lifecycle run to the response. Direct weekday and technical tools bind their
creation attempt to the dispatched UUID. Both paths verify the returned ordered
snapshot identities before committing evidence. Existing durable IDs and retry
records retain their original meaning.

Local chat uses a validated
per-message scope over this service; model arguments cannot supply operation identities
or alter the pinned request. Status inspection never dispatches a calculation.

History discovers operations on startup, entry and Refresh. Check status, Resume study and
Open report remain distinct actions. Known receipts survive refresh failure; reports
are invalidated when their lifecycle header changes. Conversations link to their
operations through the saved origin. Configured model actions keep operation cards
independently of text completion. See [local chat](local-chat.md) for the transcript contract.

On macOS, the five-operation T12 follow-up acceptance workspace produced a median
list latency of 5.6 ms across three paired calls (offset 0, limit 20). Inspecting
every operation took 3.076 s on the same inputs. Both paths returned matching
operation metadata and financial references. This measurement covers the native
bridge call, excluding rendering and application startup.

## Storage

SQLite migration 2 adds operation tables while preserving migration 1 bytes and checksum.
Migration 4 admits catch-up operations and preserves existing records, signals,
foreign keys, immutable guards and chat-origin discovery.
Migration 5 admits disclosure reaction operations and preserves those invariants.
Migration 6 admits FX-stock operations and indexes retained macro and context references.
The migration runner validates the ordered checksum prefix and rejects missing, changed or
unknown migrations. Calculations
run outside metadata transactions. Keep database and immutable artifacts together using
the [consistent backup guidance](../market-data/sqlite-workspace.md).
