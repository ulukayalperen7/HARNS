import test from "node:test"
import assert from "node:assert/strict"
import type { ResearchView, StoredStudyEvidence, StoredStudyInterpretation, StudyEvidenceRow } from "../src/lib/desktop.ts"
import { evidenceCaveats, evidencePeriod, evidenceRoleGroups, evidenceRowLabel, interpretationConclusion, readableId, sourceReferenceEntries, studyEvidencePolicy } from "../src/lib/study-evidence.ts"

const ref = (digit: string) => ({ key: digit.repeat(64), digest: digit.repeat(64), size: 10 })

function view(policy: string, mode: string, changes: Partial<ResearchView> = {}): ResearchView {
  return {
    run: { run_id: "run", state: "HUMAN_REVIEW_PENDING", assessment: "INCONCLUSIVE", policy: { name: policy, version: "1" } },
    result: { mode, measurements: { pair_count: 660 } },
    analytical_state: null,
    point_in_time_eligible: false,
    ...changes,
  }
}

const weekdayRow: StudyEvidenceRow = {
  evidence_id: "w1", claim_id: "out_of_sample:full_pattern_match_rate", value: "0", unit: "fraction", period: "out_of_sample",
  sample_count: 3, role: "context", artifact_locator: "/measurements/summaries/1/full_pattern_match_rate",
  source_refs: { financial_run_id: "financial", report: ref("a"), snapshot_ids: ["snapshot"] },
}
const fxRow: StudyEvidenceRow = {
  evidence_id: "f1", claim_id: "pair_count", label: "Paired returns", value: 660, unit: "pairs",
  period: { start: "2024-01-03", end: "2026-09-10" }, sample_count: 660, role: "context", artifact_locator: "/measurements/pair_count",
  source_refs: {
    report: ref("a"), financial_run_id: "financial", stock_snapshot_id: "stock", macro_context: ref("b"),
    calendar: { calendar_id: "xist", digest: "c".repeat(64), artifact: ref("c") },
  },
}

test("evidence gate follows the registered evidence policies and keeps follow-up FX-only", () => {
  const fx = studyEvidencePolicy(view("fx_stock_analysis", "descriptive_assumed_latest_vintage"))
  assert.equal(fx?.evidencePolicyId, "fx_stock_descriptive_measurement")
  assert.equal(fx?.followup, true)
  const weekday = studyEvidencePolicy(view("weekday_analysis", "descriptive_latest_vintage", { result: { mode: "descriptive_latest_vintage" } }))
  assert.equal(weekday?.evidencePolicyId, "weekday_descriptive_measurement")
  assert.equal(weekday?.followup, false)
  assert.equal(studyEvidencePolicy(view("technical_analysis", "descriptive_latest_vintage"))?.evidencePolicyId, "technical_descriptive_measurement")
  assert.equal(studyEvidencePolicy(view("disclosure_reaction_analysis", "descriptive_assumed_time_latest_vintage"))?.evidencePolicyId, "disclosure_reaction_descriptive_measurement")
  assert.equal(studyEvidencePolicy(view("catchup_analysis", "descriptive_latest_vintage"))?.evidencePolicyId, "catchup_descriptive_measurement")
  for (const blocked of [
    view("technical_analysis", "strict"),
    view("disclosure_reaction_analysis", "strict"),
    view("catchup_analysis", "strict"),
    view("constructor", "descriptive_latest_vintage"),
    view("weekday_analysis", "strict"),
    view("fx_stock_analysis", "descriptive_assumed_latest_vintage", { result: { mode: "descriptive_assumed_latest_vintage", measurements: { pair_count: 0 } } }),
    view("weekday_analysis", "descriptive_latest_vintage", { point_in_time_eligible: true }),
    view("weekday_analysis", "descriptive_latest_vintage", { run: { run_id: "run", state: "BLOCKED", assessment: "INCONCLUSIVE", policy: { name: "weekday_analysis", version: "1" } } }),
    view("weekday_analysis", "descriptive_latest_vintage", { run: { run_id: "run", state: "CLOSED", assessment: "SUPPORTED", policy: { name: "weekday_analysis", version: "1" } } }),
    view("weekday_analysis", "descriptive_latest_vintage", { run: { run_id: "run", state: "CLOSED", assessment: "INCONCLUSIVE", policy: { name: "weekday_analysis", version: "2" } } }),
  ]) assert.equal(studyEvidencePolicy(blocked), null)
})

test("evidence rows render labels, periods and sources for FX and weekday bundles", () => {
  assert.equal(readableId("fx_stock_descriptive_measurement"), "FX stock descriptive measurement")
  assert.equal(readableId("weekday_descriptive_measurement"), "Weekday descriptive measurement")
  assert.equal(evidenceRowLabel(weekdayRow), "Full pattern match rate")
  assert.equal(evidenceRowLabel({ ...weekdayRow, period: "in_sample" }), "Out of sample · full pattern match rate")
  assert.equal(evidenceRowLabel(fxRow), "Paired returns")
  assert.equal(evidencePeriod(weekdayRow), "Out of sample")
  assert.equal(evidencePeriod(fxRow), "2024-01-03 to 2026-09-10")
  assert.deepEqual(sourceReferenceEntries(weekdayRow.source_refs), [
    ["Financial run", "financial"], ["Report SHA-256", "a".repeat(64)], ["Snapshot ids", "snapshot"],
  ])
  assert.deepEqual(sourceReferenceEntries(fxRow.source_refs), [
    ["Report SHA-256", "a".repeat(64)], ["Financial run", "financial"], ["Stock snapshot", "stock"],
    ["Macro context SHA-256", "b".repeat(64)], ["Calendar", "xist"], ["Calendar SHA-256", "c".repeat(64)],
  ])
  const groups = evidenceRoleGroups([weekdayRow, { ...weekdayRow, evidence_id: "w2", role: "supporting" }, { ...weekdayRow, evidence_id: "w3", role: "contradicting" }])
  assert.deepEqual(groups.map(group => [group.role, group.rows.map(row => row.evidence_id)]), [["supporting", ["w2"]], ["contradicting", ["w3"]], ["context", ["w1"]]])
})

test("caveats come from FX caveats or weekday required-context warnings without duplicates", () => {
  const bundle = { caveats: [{ caveat_id: "latest_vintage_not_point_in_time", label: "The sample uses a latest-vintage source.", artifact_locator: null }] } as StoredStudyEvidence["bundle"]
  assert.deepEqual(evidenceCaveats(bundle), [{ id: "latest_vintage_not_point_in_time", label: "The sample uses a latest-vintage source." }])
  const weekday = { required_context: { warnings: ["exceptional_closures_unverified", "no_significance_or_stability_claim"], measurement_warnings: ["no_significance_or_stability_claim"] } } as StoredStudyEvidence["bundle"]
  assert.deepEqual(evidenceCaveats(weekday), [
    { id: "exceptional_closures_unverified", label: "Exceptional closures unverified" },
    { id: "no_significance_or_stability_claim", label: "No significance or stability claim" },
  ])
})

test("interpretation conclusion renders every policy field except summary and verification", () => {
  type Verified = Extract<StoredStudyInterpretation, { state: "verified" }>["interpretation"]
  const weekday: Verified = { holdout_pattern: "not_observed", summary: "No completed holdout week matched.", verification: { bundle_id: "bundle" } }
  assert.deepEqual(interpretationConclusion(weekday), [["Holdout pattern", "Not observed"]])
  const technical: Verified = { endpoint_vs_window: "within_window_more", summary: "More within-window gains.", verification: { bundle_id: "bundle" } }
  assert.deepEqual(interpretationConclusion(technical), [["Positive closes across completed horizons", "At least one horizon had more within-window gains than endpoint gains"]])
  const fx: Verified = { direction: "negative", summary: "Negative.", verification: { bundle_id: "bundle", claims: [fxRow], caveat_ids: [] } }
  assert.deepEqual(interpretationConclusion(fx), [["Direction", "Negative"]])
})

test("disclosure rows use horizons and string caveats", () => {
  const row: StudyEvidenceRow = {
    evidence_id: "d1", claim_id: "h5:benchmark_difference:nonpositive", value: 7, unit: "events", horizon: 5,
    sample_count: 11, role: "contradicting", artifact_locator: "/measurements/horizon_summaries/1",
    source_refs: { financial_run_id: "financial", report: ref("a"), snapshot_ids: ["snapshot"] },
  }
  assert.equal(evidencePeriod(row), "5-session horizon")
  assert.equal(evidencePeriod({ ...row, horizon: undefined }), "")
  const bundle = { caveats: ["assumed_full_close", { caveat_id: "zero_pairs", label: "Zero pairs", artifact_locator: null }] } as unknown as StoredStudyEvidence["bundle"]
  assert.deepEqual(evidenceCaveats(bundle), [{ id: "assumed_full_close", label: "Assumed full close" }, { id: "zero_pairs", label: "Zero pairs" }])
})
