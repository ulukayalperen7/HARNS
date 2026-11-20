import test from "node:test"
import assert from "node:assert/strict"
import { catchUpBounds, catchUpRequest, initialCatchUpDraft, selectCatchUpSources } from "../src/lib/catch-up-study.ts"
import type { Snapshot } from "../src/lib/desktop.ts"

const source: Snapshot = { snapshot_id: "11111111-1111-4111-8111-111111111111", symbol: "FIRST.IS", start: "2024-01-01", end_exclusive: "2026-11-21", row_count: 500, rejected: false, diagnostics: [], quarantine_available: false, parent_snapshot_id: null, provider: null, source: null, fetched_at: null }
const peer = { ...source, snapshot_id: "22222222-2222-4222-8222-222222222222", symbol: "PEER.IS", start: "2024-02-01", end_exclusive: "2026-10-01" }
const draft = selectCatchUpSources(initialCatchUpDraft, [peer, source])

test("multiple pinned snapshots intersect inclusive date bounds and submit strict mode in selection order", () => {
  assert.deepEqual(catchUpRequest(draft), {
    snapshot_ids: [peer.snapshot_id, source.snapshot_id],
    parameters: { start: "2024-02-01", as_of: "2026-09-30", split: null, reference: "selected_group", lag_threshold: "0.05" },
    descriptive: false,
  })
  assert.equal(catchUpBounds([source, { ...peer, start: "2026-11-21", end_exclusive: "2026-11-22" }]), null)
  assert.deepEqual(catchUpBounds([source, { ...peer, start: "2026-11-20", end_exclusive: "2026-11-22" }]), { start: "2026-11-20", as_of: "2026-11-20" })
})

test("split and target-excluded reference are explicit and changing the pinned inputs clears descriptive consent", () => {
  const descriptive = { ...draft, split: "2025-01-01", reference: "other_peers" as const, descriptive: true, lag_threshold: "0.0400" }
  assert.deepEqual(catchUpRequest(descriptive), {
    snapshot_ids: [peer.snapshot_id, source.snapshot_id],
    parameters: { start: "2024-02-01", as_of: "2026-09-30", split: "2025-01-01", reference: "other_peers", lag_threshold: "0.0400" },
    descriptive: true,
  })
  const narrowed = selectCatchUpSources(descriptive, [peer, { ...source, end_exclusive: "2026-08-01" }])
  assert.equal(narrowed.as_of, "2026-07-31")
  assert.equal(narrowed.split, "2025-01-01")
  assert.equal(narrowed.descriptive, false)
})

test("source validation requires two through eight accepted distinct snapshots and instruments", () => {
  const expanded = Array.from({ length: 9 }, (_, index) => ({ ...source, snapshot_id: `source-${index}`, symbol: `SYMBOL${index}.IS` }))
  for (const sources of [[source], [source, { ...peer, rejected: true }], [source, { ...peer, snapshot_id: source.snapshot_id }], [source, { ...peer, symbol: source.symbol }], expanded]) {
    assert.throws(() => catchUpRequest({ ...draft, sources }), /2 to 8 distinct instruments/)
  }
  assert.equal(catchUpRequest({ ...draft, sources: expanded.slice(0, 8) }).snapshot_ids.length, 8)
})

test("out-of-range dates, invalid chronological partitions and invalid thresholds block the request", () => {
  for (const changes of [{ start: "2024-01-01" }, { as_of: "2026-10-01" }, { start: "2024-02-30" }, { as_of: "2024-01-31" }]) {
    assert.throws(() => catchUpRequest({ ...draft, ...changes }), /common retained interval/)
  }
  for (const split of [draft.start, "2026-10-01", "2026-02-30"]) {
    assert.throws(() => catchUpRequest({ ...draft, split }), /optional sample split/)
  }
  for (const lag_threshold of ["0", "0.000", "1.0001", "2", "1e-4", `0.${"0".repeat(28)}1`]) {
    assert.throws(() => catchUpRequest({ ...draft, lag_threshold }), /lag threshold/)
  }
})
