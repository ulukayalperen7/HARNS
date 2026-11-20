import test from "node:test"
import assert from "node:assert/strict"
import type { ResearchReport, Snapshot, TechnicalParameters } from "../src/lib/desktop.ts"
import {
  buildStudyResult,
  completedCalculation,
  dequeueInspection,
  enqueueInspection,
  freezeTechnicalParameters,
  handoffAfterResult,
  freezeWeekdayParameters,
  nextHandoffBinding,
  retainStudyResult,
  runEvidence,
  snapshotEvidence,
  shouldApplyStudyHandoff,
  studyFormModeForHandoff,
  studyResultRunId,
  studyRunNotice,
} from "../src/lib/research-handoff.ts"
import type { StudyHandoff, StudyResult } from "../src/lib/research-workspace.ts"

const snapshot: Snapshot = {
  snapshot_id: "snap-0001", symbol: "THYAO.IS", start: "2024-01-02", end_exclusive: "2024-06-01",
  row_count: 100, rejected: false, diagnostics: [], quarantine_available: false,
  parent_snapshot_id: null, provider: "yahoo", source: null, fetched_at: null,
}
const handoff: StudyHandoff = { id: "handoff-1", conversation_id: "conv-1", turn_id: "turn-1", kind: "weekday", snapshot }
function report(state: string, assessment: string | null = null): ResearchReport {
  return { view: { run: { run_id: "run-1", state, assessment } }, report_html: "<!doctype html>", events: [] }
}

test("handoff maps onto the existing weekday/technical form modes", () => {
  assert.equal(studyFormModeForHandoff({ ...handoff, kind: "weekday" }), "new")
  assert.equal(studyFormModeForHandoff({ ...handoff, kind: "technical" }), "technical")
})

test("submitted weekday parameters are captured as a frozen copy", () => {
  const submitted = { start: "2024-01-02", split: "2024-03-01", as_of: "2024-05-31", per_side_cost_bps: "12.5" }
  const frozen = freezeWeekdayParameters(submitted)
  assert.ok(Object.isFrozen(frozen))
  submitted.start = "2025-01-01"
  assert.equal(frozen.start, "2024-01-02")
})

test("submitted technical parameters are deep-frozen, including shared indicator and trend defaults", () => {
  const parameters: TechnicalParameters = {
    start: "2024-01-02", split: "2024-03-01", as_of: "2024-05-31",
    indicators: { bb_period: 20, bb_multiplier: "2", rsi_period: 14, atr_period: 10, supertrend_multiplier: "3", volume_period: 20, conversion_period: 9, base_period: 26, span_period: 52, cloud_shift: 26 },
    trend: { sma_periods: [20, 50, 200], ema_periods: [12, 26], kama_period: 10, kama_fast: 2, kama_slow: 30, macd_fast: 12, macd_slow: 26, macd_signal: 9, pivot_left: 3, pivot_right: 3 },
    horizons: [1, 3, 5], high_volume_ratio: "1.5", min_sample: 20, persistence: 3,
  }
  const frozen = freezeTechnicalParameters(parameters)
  assert.ok(Object.isFrozen(frozen) && Object.isFrozen(frozen.indicators as object) && Object.isFrozen(frozen.trend as object))
  assert.ok(Object.isFrozen((frozen.trend as { sma_periods: number[] }).sma_periods))
  assert.ok(Object.isFrozen(frozen.horizons as number[]))
  parameters.horizons.push(10)
  parameters.trend.sma_periods.push(100)
  assert.deepEqual((frozen.horizons as number[]), [1, 3, 5])
  assert.deepEqual((frozen.trend as { sma_periods: number[] }).sma_periods, [20, 50, 200])
})

test("study result binds the original handoff, submitted snapshot and exact frozen parameters", () => {
  const parameters = freezeWeekdayParameters({ start: "2024-01-02", split: "2024-03-01", as_of: "2024-05-31", per_side_cost_bps: "0" })
  const result = buildStudyResult(handoff, "weekday", "snap-0001", parameters, report("HUMAN_REVIEW_PENDING"))
  assert.ok(Object.isFrozen(result))
  assert.equal(result.handoff_id, "handoff-1")
  assert.equal(result.conversation_id, "conv-1")
  assert.equal(result.turn_id, "turn-1")
  assert.equal(result.snapshot_id, "snap-0001")
  assert.equal(result.kind, "weekday")
  assert.equal(result.report.view.run.run_id, "run-1")
  assert.ok(Object.isFrozen(result.parameters))
})

test("each retained run identity is emitted once; an idempotent retry creates no synthetic duplicate", () => {
  const result = buildStudyResult(handoff, "weekday", "snap-0001", {}, report("HUMAN_REVIEW_PENDING"))
  const first = retainStudyResult(new Set(), result)
  assert.ok(first.emit)
  assert.equal(studyResultRunId(first.emit), "run-1")
  const retry = retainStudyResult(first.retained, buildStudyResult(handoff, "weekday", "snap-0001", {}, report("HUMAN_REVIEW_PENDING")))
  assert.equal(retry.emit, null)
  assert.ok(retry.retained.has("run-1"))
  const other = retainStudyResult(retry.retained, buildStudyResult({ ...handoff, id: "handoff-2" }, "weekday", "snap-0001", {}, { ...report("HUMAN_REVIEW_PENDING"), view: { run: { run_id: "run-2", state: "HUMAN_REVIEW_PENDING" } } }))
  assert.ok(other.emit)
  assert.equal(studyResultRunId(other.emit), "run-2")
})

test("a manual source or mode switch cancels an unsubmitted handoff binding; a new handoff replaces it", () => {
  const applied = nextHandoffBinding(null, { type: "applied", handoff })
  assert.equal(applied?.id, "handoff-1")
  assert.equal(nextHandoffBinding(applied, { type: "manual-source" }), null)
  const reapplied = nextHandoffBinding(null, { type: "applied", handoff })
  assert.equal(nextHandoffBinding(reapplied, { type: "manual-mode" }), null)
  const replaced = nextHandoffBinding(reapplied, { type: "applied", handoff: { ...handoff, id: "handoff-2" } })
  assert.equal(replaced?.id, "handoff-2")
})

test("blocked and failed saved runs are not presented as successful calculations", () => {
  assert.ok(completedCalculation(report("HUMAN_REVIEW_PENDING")))
  assert.ok(!completedCalculation(report("HUMAN_REVIEW_PENDING", "BLOCKED_BY_DATA_QUALITY")))
  assert.ok(!completedCalculation(report("FAILED")))
  assert.ok(!completedCalculation(report("DATA_QUALITY_CHECKED")))
  assert.equal(studyRunNotice("Weekday study", report("HUMAN_REVIEW_PENDING")), "Weekday study saved.")
  assert.equal(studyRunNotice("Technical study", report("HUMAN_REVIEW_PENDING", "BLOCKED_BY_DATA_QUALITY")), "Technical study retained without completing the calculation: human review pending · blocked by data quality.")
  assert.equal(studyRunNotice("Weekday study", report("FAILED")), "Weekday study retained without completing the calculation: failed.")
})

test("evidence labels use the actual symbol or scenario kind plus the short record ID", () => {
  assert.deepEqual(snapshotEvidence(snapshot), { kind: "snapshot", id: "snap-0001", label: "THYAO.IS · snap-000", snapshot })
  assert.deepEqual(runEvidence("run-1234567890", "Weekday study"), { kind: "run", id: "run-1234567890", label: "Weekday study · run-1234" })
  assert.deepEqual(runEvidence("run-1234567890", null), { kind: "run", id: "run-1234567890", label: "run-1234" })
})

test("pending external inspections queue without dropping or reordering requests", () => {
  let queue = enqueueInspection([], "run-a")
  queue = enqueueInspection(queue, "run-b")
  queue = enqueueInspection(queue, "run-b")
  assert.deepEqual(queue, ["run-a", "run-b"])
  const first = dequeueInspection(queue)
  assert.equal(first.runId, "run-a")
  const second = dequeueInspection(first.queue)
  assert.equal(second.runId, "run-b")
  const empty = dequeueInspection(second.queue)
  assert.equal(empty.runId, null)
  assert.deepEqual(empty.queue, [])
})

test("a StudyResult shape stays assignable to the shared conversation contract", () => {
  const shared: StudyResult = buildStudyResult(handoff, "technical", "snap-0001", freezeTechnicalParameters({
    start: "2024-01-02", split: "2024-03-01", as_of: "2024-05-31",
    indicators: { bb_period: 20, bb_multiplier: "2", rsi_period: 14, atr_period: 10, supertrend_multiplier: "3", volume_period: 20, conversion_period: 9, base_period: 26, span_period: 52, cloud_shift: 26 },
    trend: { sma_periods: [20, 50], ema_periods: [12, 26], kama_period: 10, kama_fast: 2, kama_slow: 30, macd_fast: 12, macd_slow: 26, macd_signal: 9, pivot_left: 3, pivot_right: 3 },
    horizons: [1, 3], high_volume_ratio: "1.5", min_sample: 20, persistence: 3,
  }), report("HUMAN_REVIEW_PENDING"))
  assert.equal(shared.kind, "technical")
})

test("late completion preserves a newer pending handoff and cannot relabel an immutable report", () => {
  const submittedReport = report("FAILED")
  const parameters = { start: "2024-01-02", as_of: "2024-05-31", descriptive: true }
  const result = buildStudyResult(handoff, "weekday", snapshot.snapshot_id, parameters, submittedReport)
  const newer = { ...handoff, id: "handoff-new", conversation_id: "conversation-new" }
  assert.strictEqual(handoffAfterResult(newer, handoff.id), newer)
  assert.equal(handoffAfterResult(handoff, handoff.id), null)
  parameters.as_of = "2026-01-01"
  submittedReport.view.run.run_id = "mutated-after-navigation"
  assert.equal(result.parameters.as_of, "2024-05-31")
  assert.equal(result.parameters.descriptive, true)
  assert.equal(result.conversation_id, "conv-1")
  assert.equal(result.report.view.run.run_id, "run-1")
  assert.equal(result.report.view.run.state, "FAILED")
})

test("rejected source diagnostics remain discussable without changing rejection or consent", () => {
  const rejected = { ...snapshot, rejected: true, diagnostics: [{ code: "missing_ohlc", severity: "error", session_date: "2024-03-01" }] }
  const evidence = snapshotEvidence(rejected)
  assert.equal(evidence.kind, "snapshot")
  if (evidence.kind !== "snapshot") throw new Error("Expected source evidence")
  assert.equal(evidence.snapshot.rejected, true)
  assert.deepEqual(evidence.snapshot.diagnostics, rejected.diagnostics)
  assert.equal("descriptive" in evidence, false)
})

test("a newer handoff waits for an active study and restores its form after the earlier run completes", () => {
  const appliedId = "handoff-A"
  assert.equal(shouldApplyStudyHandoff("handoff-B", appliedId, true), false)
  const completed = handoffAfterResult({ ...handoff, id: "handoff-B" }, "handoff-A")
  assert.equal(completed?.id, "handoff-B")
  assert.equal(shouldApplyStudyHandoff(completed?.id ?? null, appliedId, false), true)
  assert.equal(studyFormModeForHandoff({ ...handoff, id: "handoff-B", kind: "technical" }), "technical")
  assert.equal(shouldApplyStudyHandoff("handoff-B", "handoff-B", false), false)
  assert.equal(shouldApplyStudyHandoff(null, "handoff-B", false), false)
})
