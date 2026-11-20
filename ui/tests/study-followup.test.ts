import test from "node:test"
import assert from "node:assert/strict"
import type { ResearchReport, StoredStudyReview, StudyOperationView, FxStockRequest } from "../src/lib/desktop.ts"
import { studyFollowupOrigin } from "../src/lib/study-followup.ts"
import { createStudySubmission, acceptStudyOperation, conversationStudyOrigin } from "../src/lib/study-operations.ts"

const review = { run_id: "parent", review_id: "closing", disposition: "REQUEST_MORE_ANALYSIS" } as StoredStudyReview
const report = { view: { run: { run_id: "parent", state: "CLOSED" }, result: null, analytical_state: null }, report_html: "", events: [{ command: { attempt_id: "closing", target: "CLOSED", at: "today", actor_role: "human", actor_id: "review", skip_reason: null, artifact: { key: "proof", digest: "digest", size: 12 } }, before: { run_id: "parent", state: "HUMAN_REVIEW_PENDING" }, after: { run_id: "parent", state: "CLOSED" } }] } satisfies ResearchReport

test("follow-up referral pins the closing review, without substituting later dispositions", () => {
  const origin = studyFollowupOrigin(report, review)
  assert.deepEqual(origin, { follow_up: { parent_run_id: "parent", parent_review_id: "closing", closure: { key: "proof", digest: "digest", size: 12 } } })
  for (const changed of [{ ...review, disposition: "ACCEPT" }, { ...review, review_id: "later" }, { ...review, run_id: "other" }]) {
    assert.equal(studyFollowupOrigin(report, changed as StoredStudyReview), null)
  }
  const pending = structuredClone(report); pending.view.run.state = "HUMAN_REVIEW_PENDING"
  assert.equal(studyFollowupOrigin(pending, review), null)
  const missing = structuredClone(report) as ResearchReport; delete missing.events[0].command.artifact
  assert.equal(studyFollowupOrigin(missing, review), null)
})

test("follow-up retries retain immutable parent and closure, and reject swapped receipts", () => {
  const origin = studyFollowupOrigin(report, review)!
  const request = { snapshot_id: "source", macro_context: { key: "fx", digest: "fx", size: 3 }, macro_bundle: null, context_selection: null, descriptive: false, parameters: { start: "2026-01-01", as_of: "2026-04-01T00:00:00Z", currency: "USD", minimum_pairs: 3, assumed_full_close_time: null, assumed_half_close_time: null } } satisfies FxStockRequest
  const submission = createStudySubmission("submission", "fx-stock", request, origin)
  origin.follow_up.parent_run_id = "replaced"
  const operation = { operation_id: "operation", submission_id: "submission", attempt_id: "attempt", kind: "fx-stock", request, origin: submission.origin, configuration: { key: "config", digest: "digest", size: 1 }, created_at: "today" } as StudyOperationView["operation"]
  const view = { operation, signal: null, status: "PREPARED", run: null, financial_receipt: null, error: null, report: null } satisfies StudyOperationView
  assert.equal(acceptStudyOperation(submission, view).operation_id, "operation")
  const swapped = structuredClone(view)
  if (swapped.operation.origin && "follow_up" in swapped.operation.origin) swapped.operation.origin.follow_up.closure.digest = "other"
  assert.throws(() => acceptStudyOperation(submission, swapped), /does not match/)
})

test("follow-up origins do not enter conversation recovery", () => {
  assert.equal(conversationStudyOrigin(studyFollowupOrigin(report, review)), null)
  assert.deepEqual(conversationStudyOrigin({ conversation_id: "chat", turn_id: "turn", handoff_id: "handoff" }), { conversation_id: "chat", turn_id: "turn", handoff_id: "handoff" })
})
