import { strict as assert } from "node:assert"
import { test } from "node:test"
import type { ResearchView, Snapshot } from "../src/lib/desktop.ts"
import { formatMeasurement, measuredCounts, reportAssessment, reportConclusion, reportSources } from "../src/lib/report-presentation.ts"

function view(assessment: string, overrides?: Partial<ResearchView>): ResearchView {
  return {
    run: { run_id: "retained-run", state: "HUMAN_REVIEW_PENDING", assessment },
    analytical_state: null, result: { assessment }, ...overrides,
  }
}

test("reports distinguish blocked quality from inconclusive assessment and unavailable outcomes", () => {
  assert.match(reportConclusion(view("BLOCKED_BY_DATA_QUALITY", { result: null })), /required checks/)
  assert.match(reportConclusion(view("INCONCLUSIVE")), /inconclusive/)
  assert.match(reportConclusion(view("SUPPORTED", { analytical_state: "ANALYSIS_UNSAFE" })), /could not support/)
  assert.equal(reportAssessment("WEAKLY_SUPPORTED"), "Weakly supported")
  assert.equal(reportAssessment("FUTURE_STATUS"), "See report")
})

test("source presentation only resolves saved snapshot identities", () => {
  const source: Snapshot = {
    snapshot_id: "source", symbol: "FIXTURE", start: "2026-01-01", end_exclusive: "2026-01-30",
    row_count: 1, rejected: false, diagnostics: [], quarantine_available: false,
    parent_snapshot_id: null, provider: null, source: null, fetched_at: null,
  }
  const linked = view("INCONCLUSIVE", { source_run: { snapshot_ids: ["source", "unknown"] }, request: { snapshot_id: "source" } })
  assert.deepEqual(reportSources(linked, [source]), { records: [source], missing: 1 })
  assert.deepEqual(reportSources(view("INCONCLUSIVE"), [source]), { records: [], missing: 0 })
})

test("display formatting leaves the retained value intact and chart counts require a valid denominator", () => {
  const result = { mean_return: "0.12345678901234567890" }
  assert.equal(formatMeasurement(result.mean_return), "0.12345679")
  assert.equal(result.mean_return, "0.12345678901234567890")
  assert.equal(formatMeasurement(null), "Unavailable")
  assert.deepEqual(measuredCounts(11, [0, 3]), { completed: 11, positives: [0, 3] })
  assert.equal(measuredCounts(0, [0]), null)
  assert.equal(measuredCounts(2, [4]), null)
  assert.equal(measuredCounts(2, ["1"]), null)
})
