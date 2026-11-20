import assert from "node:assert/strict"
import test from "node:test"
import { addEvidence, retainStudyResult } from "../src/lib/workspace-state.ts"
import type { SelectedEvidence, StudyResult } from "../src/lib/research-workspace.ts"

const reference = (id: string): SelectedEvidence => ({ kind: "run", id, label: id })

test("selected evidence deduplicates identities and explicitly bounds four references", () => {
  const first = [reference("a"), reference("b"), reference("c"), reference("d")]
  assert.equal(addEvidence(first, reference("b")).evidence, first)
  const excess = addEvidence(first, reference("e"))
  assert.equal(excess.evidence, first)
  assert.ok(excess.error)
})

test("selected source metadata is copied instead of tracking an editable caller object", () => {
  const incoming = reference("a")
  const result = addEvidence([], incoming)
  incoming.label = "changed"
  assert.equal(result.evidence[0].label, "a")
  assert.equal(result.error, "")
})

function saved(conversation: string, cutoff: string): StudyResult {
  return { handoff_id: "request", conversation_id: conversation, turn_id: "turn", kind: "weekday", snapshot_id: "source", parameters: { as_of: cutoff }, report: { view: { run: { run_id: "run", state: "HUMAN_REVIEW_PENDING" }, result: null, analytical_state: "INVESTIGATE" }, report_html: "<p>Retained fixture</p>", events: [] } }
}

test("retry cards preserve the original retained result and submitted parameters", () => {
  const result = saved("conversation", "2026-09-10")
  const retained = retainStudyResult([], result)
  result.parameters.as_of = "2026-09-11"
  assert.equal(retained[0].parameters.as_of, "2026-09-10")
  assert.equal(retainStudyResult(retained, result), retained)
})

test("a returned study stays bound to its originating conversation", () => {
  const retained = retainStudyResult([], saved("first", "2026-09-10"))
  const next = retainStudyResult(retained, saved("second", "2026-09-10"))
  assert.deepEqual(next.map(item => item.conversation_id), ["first", "second"])
})
