import test from "node:test"
import assert from "node:assert/strict"
import { disclosureArtifactReference, disclosureBundleDraft, disclosureId, disclosureInstant, disclosurePriceMatches, disclosureStudyRequest, initialDisclosureDraft, parseDisclosureJson } from "../src/lib/disclosure-study.ts"
import { acceptStudyOperation, createStudySubmission, operationReceiptMismatch } from "../src/lib/study-operations.ts"
import type { RetainedDisclosure, Snapshot, StudyOperationView } from "../src/lib/desktop.ts"

const ids = ["stock", "index", "peer-z", "peer-a"]
const snapshots: Snapshot[] = ids.map(id => ({ snapshot_id: id, symbol: id, start: "2024-01-01", end_exclusive: "2026-09-11", row_count: 520, rejected: false, diagnostics: [], quarantine_available: false, parent_snapshot_id: null, provider: null, source: null, fetched_at: null, price_unit: id === "index" ? "index-points" : "quote-per-share" }))
const ref = (key: string) => ({ key: key.repeat(64), digest: key.repeat(64), size: 123 })
const records: RetainedDisclosure[] = [7, 8].map((id, index) => ({ ref: ref(index ? "e" : "f"), disclosure_id: id, issuer_ref: "issuer:path", title: `KAP ${id}`, published_at: null }))
const draft = { ...initialDisclosureDraft, stock: ids[0], index: ids[1], peers: ids.slice(2), filings: records, asOf: "2026-09-10T23:59:59+03:00" }
const binding = { disclosure_id: 8, issuer_ref: "issuer:transcribed", assumed_available_at: "2026-04-01T00:00:00.05+03:00", manifest: ref("c") }

test("strict disclosure request pins price roles and filing order and omits descriptive clocks", () => {
  assert.deepEqual(disclosureStudyRequest(draft, snapshots), {
    snapshot_ids: ids, disclosure_refs: records.map(record => record.ref), issuer_evidence: [],
    descriptive: false, parameters: { as_of: "2026-09-10T20:59:59+00:00", assumptions: null, compare_issuer_periods: false },
  })
})

test("issuer attachment and descriptive clocks are explicit and canonical, including subsecond availability", () => {
  const descriptive = { ...draft, issuerEvidence: [binding], compareIssuerPeriods: true, descriptive: true, assumptions: { publication_timezone: "Europe/Istanbul", full_close: "18:10", half_close: "12:40:30" } }
  const submitted = disclosureStudyRequest(descriptive, snapshots)
  assert.deepEqual(submitted.issuer_evidence, [{ ...binding, assumed_available_at: "2026-03-31T21:00:00.050000+00:00" }])
  assert.deepEqual(submitted.parameters.assumptions, { publication_timezone: "Europe/Istanbul", full_close: "18:10:00", half_close: "12:40:30" })
  assert.equal(submitted.parameters.compare_issuer_periods, true)
  const bundled = disclosureBundleDraft(submitted, records)
  assert.equal(bundled.descriptive, false)
  assert.equal(bundled.assumptions.full_close, "18:10:00")
  assert.equal(bundled.filings[0].title, "KAP 7")
  assert.deepEqual(disclosureStudyRequest({ ...bundled, descriptive: true }, snapshots), submitted)
})

test("invalid aware instants, crossed close times and unusable input selections are rejected", () => {
  for (const input of ["2026-09-10T23:59:59", "2026-02-30T23:59:59Z", "2026-09-10T24:00:00Z", "2026-09-10T11:00:00+24:00", "0001-01-01T00:00:00+00:01"]) assert.throws(() => disclosureInstant(input, "Cutoff"), /explicit UTC offset/)
  assert.equal(disclosureInstant("2026-11-20T23:59:59.000000Z", "Cutoff"), "2026-11-20T23:59:59+00:00")
  assert.throws(() => disclosureStudyRequest({ ...draft, descriptive: true, assumptions: { publication_timezone: "Europe/Istanbul", full_close: "12:00", half_close: "12:00" } }, snapshots), /half-day close/)
  assert.throws(() => disclosureStudyRequest({ ...draft, peers: [draft.peers[0], draft.stock] }, snapshots), /distinct accepted/)
  assert.throws(() => disclosureStudyRequest(draft, snapshots.map(item => item.snapshot_id === draft.stock ? { ...item, rejected: true } : item)), /distinct accepted/)
  assert.equal(disclosurePriceMatches(snapshots[1], "peer"), false)
  assert.throws(() => disclosureStudyRequest({ ...draft, stock: "index", index: "stock" }, snapshots), /use index-points/i)
  assert.throws(() => disclosureStudyRequest({ ...draft, filings: [records[0], { ...records[1], issuer_ref: "different" }] }, snapshots), /one KAP issuer/)
  assert.throws(() => disclosureStudyRequest({ ...draft, issuerEvidence: [{ ...binding, disclosure_id: 9 }] }, snapshots), /distinct selected disclosure/)
  assert.throws(() => disclosureStudyRequest({ ...draft, compareIssuerPeriods: true }, snapshots), /at least one issuer attachment/)
})

test("exact retained references and disclosure identities validate before bridge calls", () => {
  assert.deepEqual(disclosureArtifactReference(parseDisclosureJson(JSON.stringify(ref("a")))), ref("a"))
  assert.throws(() => disclosureArtifactReference({ ...ref("a"), digest: "b".repeat(64) }), /matching SHA-256/)
  assert.throws(() => disclosureArtifactReference({ ...ref("a"), path: "outside" }), /key, digest and byte size/)
  assert.throws(() => parseDisclosureJson("[]"), /valid JSON object/)
  assert.throws(() => disclosureId("0"), /positive KAP disclosure ID/)
  assert.equal(disclosureId("1612345"), 1612345)
})

test("durable registration captures exact ordered filing references and preserves source roles on recovery", () => {
  const request = disclosureStudyRequest(draft, snapshots)
  const submission = createStudySubmission("submission", "disclosure-reaction", request, null)
  const view: StudyOperationView = {
    operation: { operation_id: "operation", submission_id: submission.submission_id, attempt_id: "attempt", kind: "disclosure-reaction", request: structuredClone(request), origin: null, configuration: ref("a"), created_at: "2026-11-20" },
    signal: { operation_id: "operation", action: "dispatch", at: "2026-11-20" },
    status: "NEEDS_RECONCILIATION", run: null, report: null, error: null,
    financial_receipt: { run_id: "financial", attempt_id: "derived", snapshot_ids: [...ids], report: ref("b") },
  }
  const accepted = acceptStudyOperation(submission, view)
  request.disclosure_refs.reverse()
  assert.deepEqual(acceptStudyOperation(accepted, view), accepted)
  assert.throws(() => acceptStudyOperation(accepted, { ...view, operation: { ...view.operation, request } }), /receipt does not match/i)
  assert.equal(operationReceiptMismatch(view), false)
  view.financial_receipt!.snapshot_ids.reverse()
  assert.equal(operationReceiptMismatch(view), true)
})
