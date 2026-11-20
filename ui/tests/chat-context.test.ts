import test from "node:test"
import assert from "node:assert/strict"
import {
  boundedReceipts,
  canOriginateStudy,
  citedRunIds,
  completeResearchTurn,
  createStudyHandoff,
  describeStudyResult,
  freezeContext,
  latestTurnId,
  requestContext,
  visibleStudyResults,
  type ResearchChatMessage,
  type ToolReceipt,
} from "../src/lib/chat-evidence.ts"
import { applyChatStreamEvents, createChatStreamState, type ChatReply, type ChatStreamState, type JsonObject, type ResearchReport, type Snapshot } from "../src/lib/desktop.ts"
import type { StudyResult } from "../src/lib/research-workspace.ts"

function snapshot(overrides: Partial<Snapshot> = {}): Snapshot {
  return {
    snapshot_id: "snap-0001",
    symbol: "THYAO.IS",
    start: "2024-01-02",
    end_exclusive: "2025-01-01",
    row_count: 250,
    rejected: false,
    diagnostics: [{ code: "MISSING_SESSION", severity: "warning", session_date: "2024-04-10" }],
    quarantine_available: false,
    parent_snapshot_id: null,
    provider: "yahoo",
    source: null,
    fetched_at: "2025-01-02T08:00:00Z",
    ...overrides,
  }
}

function doneState(reply: ChatReply): ChatStreamState {
  return applyChatStreamEvents(createChatStreamState("stream"), "stream", [{ type: "done", result: reply }])
}

function reply(overrides: Partial<ChatReply> = {}): ChatReply {
  return { message: "Answer", model: "local", tool_calls: [], cited_run_ids: [], unverified: true, ...overrides }
}

function studyResult(overrides: Partial<StudyResult> & { report?: ResearchReport } = {}): StudyResult {
  const report: ResearchReport = overrides.report ?? {
    view: {
      run: { run_id: "run-0001", state: "COMPLETED", assessment: null, policy: "strict", kind: "weekday" },
      result: null,
      analytical_state: null,
    },
    report_html: "",
    events: [],
  }
  return {
    handoff_id: "handoff-0001",
    conversation_id: "conv-0001",
    turn_id: "turn-0001",
    kind: "weekday",
    snapshot_id: "snap-0001",
    parameters: { start: "2024-01-02", split: "2024-07-01", as_of: "2024-12-31", per_side_cost_bps: "0" } as JsonObject,
    report,
    ...overrides,
  }
}

const evidence = [
  { kind: "snapshot" as const, id: "snap-0001", label: "THYAO.IS 2024", snapshot: snapshot() },
  { kind: "snapshot" as const, id: "snap-0002", label: "ASELS.IS 2024", snapshot: snapshot({ snapshot_id: "snap-0002", symbol: "ASELS.IS", rejected: true }) },
  { kind: "run" as const, id: "run-0001", label: "Weekday run" },
]

test("freezeContext pins bounded snapshot and run IDs from the current selection", () => {
  const frozen = freezeContext(evidence)
  assert.deepEqual(frozen, { snapshot_ids: ["snap-0001", "snap-0002"], run_ids: ["run-0001"] })
})

test("frozen context stays independent of later selection changes", () => {
  const selection = [{ kind: "snapshot" as const, id: "snap-0001", label: "THYAO.IS", snapshot: snapshot() }]
  const frozen = freezeContext(selection)
  selection.push({ kind: "run" as const, id: "run-late", label: "Added later" })
  selection[0].label = "Changed later"
  assert.deepEqual(frozen, { snapshot_ids: ["snap-0001"], run_ids: [] })
})

test("freezeContext deduplicates repeated IDs without reordering", () => {
  const frozen = freezeContext([evidence[2], evidence[0], evidence[2]])
  assert.deepEqual(frozen, { snapshot_ids: ["snap-0001"], run_ids: ["run-0001"] })
})

test("requestContext is omitted for an empty selection and passed through otherwise", () => {
  assert.strictEqual(requestContext(freezeContext([])), undefined)
  const frozen = freezeContext(evidence)
  assert.deepStrictEqual(requestContext(frozen), { snapshot_ids: ["snap-0001", "snap-0002"], run_ids: ["run-0001"] })
})

test("completeResearchTurn commits the frozen context and turn identity with the done reply", () => {
  const frozen = freezeContext(evidence)
  const state = doneState(reply({ message: "Final", cited_run_ids: ["run-0001"] }))
  const completed = completeResearchTurn([], "Question", state, { conversationId: "conv-0001", turnId: "turn-0001", context: frozen })
  assert.equal(completed.length, 2)
  assert.deepEqual(completed[0], { role: "user", content: "Question", conversationId: "conv-0001", turnId: "turn-0001" })
  const assistant = completed[1]
  assert.equal(assistant.role, "assistant")
  assert.equal(assistant.content, "Final")
  assert.equal(assistant.conversationId, "conv-0001")
  assert.equal(assistant.turnId, "turn-0001")
  assert.deepEqual(assistant.context, { snapshot_ids: ["snap-0001", "snap-0002"], run_ids: ["run-0001"] })
  evidence.push({ kind: "run" as const, id: "run-late", label: "Added later" })
  assert.deepEqual(assistant.context, { snapshot_ids: ["snap-0001", "snap-0002"], run_ids: ["run-0001"] })
})

test("cancelled and failed streams never commit research history", () => {
  for (const terminal of [{ type: "cancelled" } as const, { type: "error", message: "EOF" } as const]) {
    const state = applyChatStreamEvents(createChatStreamState("s"), "s", [{ type: "delta", text: "Partial" }, terminal])
    const history: ResearchChatMessage[] = []
    assert.strictEqual(completeResearchTurn(history, "Q", state, { conversationId: "c", turnId: "t", context: freezeContext(evidence) }), history)
  }
})

test("latestTurnId returns the most recent real user turn identity", () => {
  const messages: ResearchChatMessage[] = [
    { role: "user", content: "First", turnId: "turn-0001" },
    { role: "assistant", content: "Answer", turnId: "turn-0001" },
    { role: "user", content: "Second", turnId: "turn-0002" },
  ]
  assert.equal(latestTurnId(messages), "turn-0002")
  assert.equal(latestTurnId([{ role: "assistant", content: "Only" }]), null)
  assert.equal(latestTurnId([]), null)
})

test("createStudyHandoff deep-clones the snapshot and carries exact handoff identity", () => {
  const source = snapshot()
  const handoff = createStudyHandoff("conv-0001", "turn-0001", "weekday", source)
  assert.equal(handoff.conversation_id, "conv-0001")
  assert.equal(handoff.turn_id, "turn-0001")
  assert.equal(handoff.kind, "weekday")
  assert.match(handoff.id, /^[0-9a-f-]{36}$/)
  source.row_count = 1
  source.diagnostics.push({ code: "LATER", severity: "error", session_date: null })
  assert.equal(handoff.snapshot.row_count, 250)
  assert.equal(handoff.snapshot.diagnostics.length, 1)
  assert.notEqual(handoff.snapshot, source)
})

test("canOriginateStudy rejects rejected snapshots and run evidence", () => {
  assert.equal(canOriginateStudy(evidence[0]), true)
  assert.equal(canOriginateStudy(evidence[1]), false)
  assert.equal(canOriginateStudy(evidence[2]), false)
})

test("visibleStudyResults keeps only the current conversation and never leaks into a new one", () => {
  const results = [studyResult(), studyResult({ handoff_id: "handoff-0002", conversation_id: "conv-0002" })]
  assert.deepEqual(visibleStudyResults(results, "conv-0001").map(item => item.handoff_id), ["handoff-0001"])
  assert.deepEqual(visibleStudyResults(results, "conv-new"), [])
})

test("citedRunIds trusts only the done payload, never model prose", () => {
  const state = doneState(reply({ message: "See run-ghost for details.", cited_run_ids: ["run-0001", "run-0001"] }))
  const completed = completeResearchTurn([], "Q", state, { conversationId: "c", turnId: "t", context: freezeContext([]) })
  assert.deepEqual(citedRunIds(completed[1].runs), ["run-0001"])
  assert.deepEqual(citedRunIds(undefined), [])
  assert.deepEqual(citedRunIds(["", "run-0002"]), ["run-0002"])
})

test("describeStudyResult reports the real run identity and truthful statuses", () => {
  const completed = describeStudyResult(studyResult())
  assert.equal(completed.runId, "run-0001")
  assert.equal(completed.headline, "Saved calculation")
  assert.equal(completed.badgeClass, "is-connected")
  assert.equal(completed.assessmentLabel, "Not assessed")
  assert.equal(completed.kindLabel, "Weekday study")
  assert.equal(completed.turnId, "turn-0001")
  assert.equal(completed.snapshotId, "snap-0001")
  assert.match(completed.parametersText, /"split":"2024-07-01"/)

  const blocked = describeStudyResult(studyResult({ report: {
    view: { run: { run_id: "run-0002", state: "BLOCKED", assessment: "point_in_time_not_established", policy: "strict", kind: "weekday" }, result: { blocked_reasons: ["source gap"] }, analytical_state: null },
    report_html: "",
    events: [],
  } }))
  assert.equal(blocked.headline, "Blocked calculation")
  assert.equal(blocked.badgeClass, "is-error")
  assert.equal(blocked.assessmentLabel, "point in time not established")

  const failed = describeStudyResult(studyResult({ kind: "technical", report: {
    view: { run: { run_id: "run-0003", state: "FAILED", assessment: null, policy: "strict", kind: "technical" }, result: null, analytical_state: null },
    report_html: "",
    events: [],
  } }))
  assert.equal(failed.headline, "Failed calculation")
  assert.equal(failed.badgeClass, "is-error")
  assert.equal(failed.kindLabel, "Technical study")

  const cancelled = describeStudyResult(studyResult({ report: {
    view: { run: { run_id: "run-0004", state: "CANCELLED", assessment: null, policy: "strict", kind: "weekday" }, result: null, analytical_state: null },
    report_html: "",
    events: [],
  } }))
  assert.equal(cancelled.headline, "Cancelled calculation")
  assert.equal(cancelled.badgeClass, "is-warning")
})

test("boundedReceipts bounds the count and text of canonical tool receipts", () => {
  const receipts: ToolReceipt[] = Array.from({ length: 12 }, (_, index) => ({
    name: `tool-${index}`,
    arguments: { run_id: `run-${index}` },
    result: { detail: "x".repeat(1000) },
  }))
  const bounded = boundedReceipts(receipts)
  assert.equal(bounded.length, 8)
  assert.equal(bounded[0].name, "tool-0")
  assert.equal(bounded[0].arguments, '{"run_id":"run-0"}')
  assert.ok(bounded[0].result.length <= 401)
  assert.ok(bounded[0].result.endsWith("…"))
})

test("a data-quality assessment is blocked even while the saved run awaits review", () => {
  const card = describeStudyResult(studyResult({ report: {
    view: { run: { run_id: "saved-blocked", state: "HUMAN_REVIEW_PENDING", assessment: "BLOCKED_BY_DATA_QUALITY" }, result: null, analytical_state: "ANALYSIS_UNSAFE" },
    report_html: "", events: [],
  } }))
  assert.equal(card.headline, "Blocked calculation")
  assert.equal(card.badgeClass, "is-error")
  assert.equal(card.stateLabel, "human review pending")
})
