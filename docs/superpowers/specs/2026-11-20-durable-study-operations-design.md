# Durable study operations

Status: implementation selected under the user's continuing execution authorization.

## Contract

T04 adds durable weekday/technical operation registration, discovery and reconciliation.
It preserves ADR0005/0006/0007 and existing financial/lifecycle handlers. Conversation
storage and model-triggered financial tools remain T08/T05 respectively.

The server assigns an operation UUID and separate financial creation-attempt UUID.
A caller submission UUID deduplicates registration; reuse with different canonical
request, kind or origin conflicts. Origin is null or exactly conversation_id, turn_id,
handoff_id UUIDs. A pinned configuration artifact contains the actual request, immutable
snapshot manifest, recipe name/version and calendar ID/digest. Registration publishes
no financial run. Existing source/date gates apply before registration.

Store immutable operation rows and an immutable per-operation signal: dispatch OR
cancel. One short transaction arbitrates their race. Cancellation succeeds only before
dispatch. A dispatch signal means the outcome may require reconciliation, not that a
worker is currently running. No leases, background scheduler or automatic restart
execution are introduced.

Execution/reconciliation reuses the same server attempt and existing idempotent study
handlers. Concurrent retries may repeat computation but cannot publish a second result.
Reads verify pinned configuration, lifecycle and financial receipts. A separate bounded
financial-attempt lookup reveals publication before lifecycle acknowledgement, including
when the lifecycle independently becomes terminal. Terminal states are never revived.
Incompatible recipe/calendar changes block execution instead of changing the request.

The registry uses additive SQLite migration2 and PostgreSQL migration4. The checksum of
SQLite migration1 remains unchanged. Metadata transactions do not enclose calculations.
Operation discovery is paged; status reads never dispatch work. Corrupt/missing records
produce explicit errors while preserving known operation identity and uncertain outcomes.

## Desktop

Typed bridge: prepare_study_operation, execute_study_operation,
get_study_operation, list_study_operations, cancel_study_operation.
These are bounded native capabilities; external MCP remains its existing seven tools.
Local model tools remain read-only. Text Stop does not cancel an already dispatched
study. A prepared-operation cancellation is distinct and does not cancel lifecycle work.

Forms register exact submitted inputs before execution and retain the submission ID
on uncertain acknowledgement. History lists durable operations after restart and offers
Check status, Resume study and Open report according to actual receipts. It never
automatically executes a prepared operation or recreates an old chat transcript/card.
Existing in-memory conversation result binding remains valid for same-session work.

## Acceptance

Test immutable registration, changed-input/origin conflicts, dispatch/cancel races,
concurrent retries, reopen, dispatch-before-handler crash, financial-commit-before-ack,
publication plus terminal cancellation, completion-before-response, corrupt artifacts,
recipe/calendar mismatch and SQLite upgrade preserving populated records. Verify the
same storage contract with PostgreSQL. Native own-package reopen must discover and
reconcile one operation without copying its ID or publishing another calculation.
