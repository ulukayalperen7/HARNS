import test from "node:test"
import assert from "node:assert/strict"
import { captureStudyConfiguration, operationMatchesScope, retainChatOperation, type ChatStudyDraft } from "../src/lib/chat-studies.ts"
import { applyChatStreamEvents, createChatStreamState, type StudyOperationView, type Snapshot } from "../src/lib/desktop.ts"
const origin = { conversation_id: "11111111-1111-4111-8111-111111111111", turn_id: "22222222-2222-4222-8222-222222222222" }
const snapshot: Snapshot = { snapshot_id: "33333333-3333-4333-8333-333333333333", symbol: "THYAO.IS", start: "2024-01-01", end_exclusive: "2026-09-11", row_count: 600, rejected: false, diagnostics: [], quarantine_available: false, parent_snapshot_id: null, provider: null, source: null, fetched_at: null }
const selection = [{ kind: "snapshot" as const, id: snapshot.snapshot_id, label: "THYAO", snapshot }]
const draft: ChatStudyDraft = { enabled: true, kind: "weekday", start: "2024-01-01", split: "2026-01-01", as_of: "2026-09-10", descriptive: false, per_side_cost_bps: "15" }
function operation(): StudyOperationView { return { operation: { operation_id: "op", submission_id: "submission", attempt_id: "workflow-attempt", kind: "weekday", request: { snapshot_id: snapshot.snapshot_id, parameters: { start: draft.start, split: draft.split, as_of: draft.as_of, per_side_cost_bps: "15" }, descriptive: false }, origin: { ...origin, handoff_id: "server-generated" }, configuration: { key: "config", digest: "digest", size: 10 }, created_at: "2026-11-20" }, signal: null, status: "PREPARED", run: null, financial_receipt: null, error: null, report: null } }
test("analysis permission defaults off and disabled scope requires nothing", () => {
  assert.equal(captureStudyConfiguration({ ...draft, enabled: false }, []), undefined)
})
test("configuration freezes explicit inputs without supplying its own correlation", () => {
  const input = { ...draft }
  const scope = captureStudyConfiguration(input, selection)!
  input.split = "2025-01-01"
  assert.equal(scope.split, "2026-01-01")
  assert.equal(scope.kind, "weekday")
  assert.equal("origin" in scope, false)
  assert.ok(Object.isFrozen(scope))
})
test("scope requires one accepted source, real dates, ordered cutoff and explicit costs", () => {
  for (const evidence of [[], [...selection, ...selection], [{ ...selection[0], snapshot: { ...snapshot, rejected: true } }]]) assert.throws(() => captureStudyConfiguration(draft, evidence), /one accepted snapshot/i)
  for (const invalid of [{ start: "" }, { split: "2026-02-30" }, { split: "2024-01-01" }, { as_of: "2026-09-11" }, { per_side_cost_bps: "" }, { per_side_cost_bps: "-1" }, { per_side_cost_bps: "NaN" }]) assert.throws(() => captureStudyConfiguration({ ...draft, ...invalid }, selection))
})
test("technical scope advertises fixed preset without weekday costs", () => {
  const scope = captureStudyConfiguration({ ...draft, kind: "technical", per_side_cost_bps: "" }, selection)!
  assert.equal(scope.kind, "technical")
  assert.equal(scope.preset, "technical-catalog:1")
  assert.equal("per_side_cost_bps" in scope, false)
})
test("operation association checks exact turn and source without assuming server handoff identity", () => {
  const scope = captureStudyConfiguration(draft, selection)!
  const view = operation()
  assert.equal(operationMatchesScope(view, { ...scope, origin }), true)
  assert.equal(operationMatchesScope({ ...view, operation: { ...view.operation, origin: { ...view.operation.origin!, turn_id: "other" } } }, { ...scope, origin }), false)
  assert.equal(operationMatchesScope({ ...view, operation: { ...view.operation, request: { ...view.operation.request, snapshot_id: "other" } } }, { ...scope, origin }), false)
  assert.equal(operationMatchesScope({ ...view, operation: { ...view.operation, request: { ...view.operation.request, descriptive: true } } }, { ...scope, origin }), false)
  const retained = { ...view, status: "RETAINED" as const, run: { run_id: "lifecycle", state: "HUMAN_REVIEW_PENDING" }, financial_receipt: { run_id: "different-financial", attempt_id: "different-financial-attempt", snapshot_ids: [snapshot.snapshot_id], report: { key: "report", digest: "digest", size: 10 } } }
  assert.equal(operationMatchesScope(retained, { ...scope, origin }), true)
  assert.equal(retainChatOperation([view], retained).length, 1)
  assert.equal(retainChatOperation([view], retained)[0].run?.run_id, "lifecycle")
})
test("operation receipts survive reset, queued done after Stop and subsequent cancellation", () => {
  const view = operation()
  const state = applyChatStreamEvents({ ...createChatStreamState("stream"), cancelRequested: true }, "stream", [{ type: "operation", operation: view }, { type: "reset" }, { type: "done", result: { message: "uncommitted", model: "local", tool_calls: [], cited_run_ids: [], unverified: true } }])
  assert.equal(state.status, "cancelled")
  assert.equal(state.result, null)
  assert.deepEqual(state.operations, [view])
  const retained = { ...view, status: "NEEDS_RECONCILIATION" as const, signal: { operation_id: "op", action: "dispatch" as const, at: "2026-11-20" } }
  const after = applyChatStreamEvents(state, "stream", [{ type: "cancelled" }], [retained])
  assert.deepEqual(after.operations, [retained])
  assert.strictEqual(applyChatStreamEvents(after, "stale", [], [view]), after)
})
test("out-of-band operation receipts survive queue error independently of text history", () => {
  const view = operation()
  const state = applyChatStreamEvents(createChatStreamState("stream"), "stream", [{ type: "error", message: "queue overflow" }], [view])
  assert.equal(state.status, "failed")
  assert.equal(state.result, null)
  assert.deepEqual(state.operations, [view])
})
test("latest out-of-band receipt wins over an earlier queued preparation event", () => {
  const prepared = operation()
  const latest = { ...prepared, status: "RETAINED" as const, run: { run_id: "lifecycle", state: "HUMAN_REVIEW_PENDING" } }
  const state = applyChatStreamEvents(createChatStreamState("stream"), "stream", [{ type: "operation", operation: prepared }, { type: "cancelled" }], [latest])
  assert.equal(state.operations[0].status, "RETAINED")
  assert.equal(state.operations[0].run?.run_id, "lifecycle")
})
test("weekday costs remove integer leading zeros while preserving decimal precision", () => {
  for (const [input, expected] of [["0010", "10"], ["01.50", "1.50"], ["000.0500", "0.0500"], ["000", "0"]]) {
    const scope = captureStudyConfiguration({ ...draft, per_side_cost_bps: input }, selection)!
    assert.equal(scope.kind, "weekday")
    if (scope.kind !== "weekday") throw new Error("Expected weekday scope")
    assert.equal(scope.per_side_cost_bps, expected)
    const view = operation()
    view.operation.request = { ...view.operation.request, parameters: { start: draft.start, split: draft.split, as_of: draft.as_of, per_side_cost_bps: expected } }
    assert.equal(operationMatchesScope(view, { ...scope, origin }), true)
  }
})
