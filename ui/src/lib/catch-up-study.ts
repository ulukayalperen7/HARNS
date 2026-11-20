import type { CatchUpRequest, Snapshot } from "./desktop"

export const catchUpSourceLimit = 8
export type CatchUpDraft = Omit<CatchUpRequest["parameters"], "split"> & { split: string; descriptive: boolean; sources: Snapshot[] }
export const initialCatchUpDraft: CatchUpDraft = { sources: [], start: "", split: "", as_of: "", lag_threshold: "0.05", reference: "selected_group", descriptive: false }

export function catchUpBounds(sources: Snapshot[]): { start: string; as_of: string } | null {
  if (!sources.length) return null
  const start = sources.map(source => source.start).sort().at(-1)!
  const end = sources.map(source => source.end_exclusive).sort()[0]
  if (start >= end) return null
  const cutoff = new Date(`${end}T00:00:00Z`)
  cutoff.setUTCDate(cutoff.getUTCDate() - 1)
  return { start, as_of: cutoff.toISOString().slice(0, 10) }
}

export function selectCatchUpSources(draft: CatchUpDraft, sources: Snapshot[]): CatchUpDraft {
  const bounds = catchUpBounds(sources)
  const dates = !bounds ? { start: "", as_of: "" } : {
    start: draft.start >= bounds.start && draft.start <= bounds.as_of ? draft.start : bounds.start,
    as_of: draft.as_of >= bounds.start && draft.as_of <= bounds.as_of ? draft.as_of : bounds.as_of,
  }
  return { ...draft, ...dates, sources, descriptive: false }
}

function validDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value < "0001-01-01") return false
  const parsed = new Date(`${value}T00:00:00Z`)
  return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value
}

export function catchUpRequest(draft: CatchUpDraft): CatchUpRequest {
  const { sources, start, split, as_of, reference, descriptive } = draft
  const snapshot_ids = sources.map(source => source.snapshot_id)
  if (sources.length < 2 || sources.length > catchUpSourceLimit || sources.some(source => source.rejected) || new Set(snapshot_ids).size !== sources.length || new Set(sources.map(source => source.symbol)).size !== sources.length) {
    throw new Error(`Select accepted snapshots for 2 to ${catchUpSourceLimit} distinct instruments.`)
  }
  const bounds = catchUpBounds(sources)
  if (!bounds || !validDate(start) || !validDate(as_of) || !(bounds.start <= start && start <= as_of && as_of <= bounds.as_of)) {
    throw new Error("Choose a start and cutoff within the common retained interval, with start at or before cutoff.")
  }
  if (split && (!validDate(split) || !(start < split && split <= as_of))) {
    throw new Error("The optional sample split must follow the study start and be at or before the cutoff.")
  }
  const lag_threshold = draft.lag_threshold.trim()
  if (!/^(?:0\.\d{1,28}|1(?:\.0{1,28})?)$/.test(lag_threshold) || !/[1-9]/.test(lag_threshold)) {
    throw new Error("Enter a lag threshold greater than 0 and up to 1, with at most 28 decimal places.")
  }
  return { snapshot_ids, parameters: { start, split: split || null, as_of, lag_threshold, reference }, descriptive }
}
