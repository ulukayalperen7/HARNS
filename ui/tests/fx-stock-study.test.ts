import test from "node:test"
import assert from "node:assert/strict"
import type { ResearchContextCatalog, RetainedContextSelection, RetainedMacroBundle, RetainedMacroContext, Snapshot, StudyOperationView } from "../src/lib/desktop.ts"
import { emptyResearchContextCatalog, fxStockPriceMatches, fxStockRequest, initialFxStockDraft, matchingFxStockAttachments, retainResearchContext } from "../src/lib/fx-stock-study.ts"
import { acceptStudyOperation, createStudySubmission, operationSnapshotIds } from "../src/lib/study-operations.ts"

const ref = (digit: string) => ({ key: digit.repeat(64), digest: digit.repeat(64), size: 81 })
const snapshot: Snapshot = {
  snapshot_id: "e77083ec-ef35-4f70-8943-5482b3d95649", symbol: "EREGL", start: "2024-01-01", end_exclusive: "2026-09-11",
  row_count: 640, rejected: false, diagnostics: [], quarantine_available: false,
  parent_snapshot_id: null, provider: "yahoo", source: "EREGL.IS", fetched_at: null, currency: "TRY", price_unit: "quote-per-share",
}
const macro: RetainedMacroContext = {
  kind: "macro_context", reference: ref("a"), label: "CBRT FX context", as_of: "2026-09-10T23:59:59.05+03:00",
  mode: "descriptive_assumed_latest_vintage", start: "2024-01-01", assumed_fixing_time: "15:30:00",
  point_in_time_eligible: false, observation_count: 640, excluded_source_count: 5, unavailable_count: 8,
}
const bundle: RetainedMacroBundle = {
  kind: "macro_bundle", reference: ref("b"), label: "Macro bundle", as_of: "2026-09-10T20:59:59.050000+00:00",
  mode: macro.mode, start: macro.start, fx_context_ref: macro.reference, available_count: 2,
  unavailable_count: 3, point_in_time_eligible: false,
}
const selection: RetainedContextSelection = {
  kind: "context_selection", reference: ref("c"), label: "Observed claims", as_of: "2026-09-10T20:59:59.05Z",
  mode: "descriptive_observed", selected_count: 3, source_count: 2, eligible_source_count: 1,
  excluded_source_count: 1, point_in_time_eligible: false, strategy_e_eligible: false, sources: [],
}
const catalog: ResearchContextCatalog = {
  ...emptyResearchContextCatalog, macro_contexts: [macro], macro_bundles: [bundle],
  context_selections: [selection, { ...selection, reference: ref("d"), as_of: "2026-09-10T20:59:59.050001+00:00" }],
}
const draft = {
  ...initialFxStockDraft, snapshotId: snapshot.snapshot_id, macroKey: macro.reference.key,
  bundleKey: bundle.reference.key, contextKey: selection.reference.key,
  start: "2024-01-01", descriptive: true, fullClose: "18:10", halfClose: "12:40:30",
}

test("FX stock submission pins exact retained references and Python-compatible UTC and close times", () => {
  const request = fxStockRequest(draft, [snapshot], catalog)
  assert.deepEqual(request, {
    snapshot_id: snapshot.snapshot_id, macro_context: macro.reference, macro_bundle: bundle.reference,
    context_selection: selection.reference, descriptive: true,
    parameters: { start: "2024-01-01", as_of: "2026-09-10T20:59:59.050000+00:00", currency: "USD",
      minimum_pairs: 20, assumed_full_close_time: "18:10:00", assumed_half_close_time: "12:40:30" },
  })
  const submission = createStudySubmission("submission", "fx-stock", request, null)
  const view: StudyOperationView = {
    operation: { operation_id: "operation", submission_id: submission.submission_id, attempt_id: "attempt", kind: "fx-stock", request, origin: null, configuration: ref("e"), created_at: "2026-11-20" },
    signal: null, status: "PREPARED", run: null, financial_receipt: null, error: null, report: null,
  }
  assert.equal(acceptStudyOperation(submission, view).operation_id, "operation")
  assert.deepEqual(operationSnapshotIds(request), [snapshot.snapshot_id])
  view.operation.request = { ...request, context_selection: null }
  assert.throws(() => acceptStudyOperation(submission, view), /receipt does not match/i)
})

test("only retained TRY equities and exact same-instant, same-mode attachments are selectable", () => {
  for (const invalid of [{ currency: "USD" }, { currency: null }, { price_unit: "index-points" }, { rejected: true }]) {
    const invalidSource = { ...snapshot, ...invalid }
    assert.equal(fxStockPriceMatches(invalidSource), false)
    assert.throws(() => fxStockRequest(draft, [invalidSource], catalog), /equity snapshot/i)
  }
  assert.deepEqual(matchingFxStockAttachments(catalog, macro).selections, [selection])
  const wrongFx = { ...catalog, macro_bundles: [{ ...bundle, fx_context_ref: ref("d") }] }
  assert.deepEqual(matchingFxStockAttachments(wrongFx, macro).bundles, [])
  assert.throws(() => fxStockRequest(draft, [snapshot], wrongFx), /attachments/i)
  assert.throws(() => fxStockRequest({ ...draft, descriptive: false }, [snapshot], catalog), /chosen study mode/i)
  assert.throws(() => fxStockRequest({ ...draft, halfClose: "19:00" }, [snapshot], catalog), /half-day close/i)
})

test("strict mode has nullable attachments and clocks, and may attach a strict selection for its exclusion audit", () => {
  const strict = { ...macro, mode: "strict" as const, assumed_fixing_time: null }
  const strictSelection = { ...selection, reference: ref("d"), mode: "strict" as const, selected_count: 0 }
  const strictCatalog = retainResearchContext(retainResearchContext(catalog, strict), strictSelection)
  const strictDraft = { ...draft, descriptive: false, bundleKey: "", contextKey: "" }
  const request = fxStockRequest(strictDraft, [snapshot], strictCatalog)
  assert.equal(request.descriptive, false)
  assert.equal(request.macro_bundle, null)
  assert.equal(request.context_selection, null)
  assert.equal(request.parameters.assumed_full_close_time, null)
  assert.equal(request.parameters.assumed_half_close_time, null)
  assert.deepEqual(matchingFxStockAttachments(strictCatalog, strict).selections, [strictSelection])
  assert.deepEqual(fxStockRequest({ ...strictDraft, contextKey: strictSelection.reference.key }, [snapshot], strictCatalog).context_selection, strictSelection.reference)
})
