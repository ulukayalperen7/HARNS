import type { FxStockRequest, MacroMode, ResearchContextCatalog, ResearchContextRecord, RetainedContextSelection, RetainedMacroBundle, RetainedMacroContext, Snapshot } from "./desktop"
import { canonicalInstant } from "./retained-source.ts"

export type FxStockDraft = {
  snapshotId: string
  macroKey: string
  bundleKey: string
  contextKey: string
  start: string
  currency: FxStockRequest["parameters"]["currency"]
  minimumPairs: string
  fullClose: string
  halfClose: string
  descriptive: boolean
}

export const initialFxStockDraft: FxStockDraft = {
  snapshotId: "", macroKey: "", bundleKey: "", contextKey: "", start: "",
  currency: "USD", minimumPairs: "20", fullClose: "", halfClose: "", descriptive: false,
}

export const emptyResearchContextCatalog: ResearchContextCatalog = {
  macro_contexts: [], macro_bundles: [], context_selections: [], source_manifests: [], truncated: false,
}

export function contextCount(count: number, singular: string): string {
  return `${count} ${singular}${count === 1 ? "" : "s"}`
}

export function retainResearchContext(catalog: ResearchContextCatalog, row: ResearchContextRecord): ResearchContextCatalog {
  const retain = <T extends ResearchContextRecord>(rows: T[], next: T) => [next, ...rows.filter(item => item.reference.key !== next.reference.key)]
  switch (row.kind) {
    case "macro_context": return { ...catalog, macro_contexts: retain(catalog.macro_contexts, row) }
    case "macro_bundle": return { ...catalog, macro_bundles: retain(catalog.macro_bundles, row) }
    case "context_selection": return { ...catalog, context_selections: retain(catalog.context_selections, row) }
    case "source_manifest": return { ...catalog, source_manifests: retain(catalog.source_manifests, row) }
  }
}

export function fxStockPriceMatches(snapshot: Snapshot): boolean {
  return !snapshot.rejected && snapshot.price_unit === "quote-per-share" && snapshot.currency === "TRY"
}

export function fxStockMacroMode(descriptive: boolean): MacroMode {
  return descriptive ? "descriptive_assumed_latest_vintage" : "strict"
}

function sameCutoff(left: string, right: string): boolean {
  return canonicalInstant(left, "Source cutoff") === canonicalInstant(right, "Source cutoff")
}

export function matchingFxStockAttachments(catalog: ResearchContextCatalog, macro: RetainedMacroContext | undefined): { bundles: RetainedMacroBundle[]; selections: RetainedContextSelection[] } {
  if (!macro) return { bundles: [], selections: [] }
  return {
    bundles: catalog.macro_bundles.filter(row => row.mode === macro.mode && row.fx_context_ref.key === macro.reference.key && row.fx_context_ref.digest === macro.reference.digest && row.fx_context_ref.size === macro.reference.size && sameCutoff(row.as_of, macro.as_of)),
    selections: catalog.context_selections.filter(row => row.mode === (macro.mode === "strict" ? "strict" : "descriptive_observed") && sameCutoff(row.as_of, macro.as_of)),
  }
}

function closeTime(clock: string): string {
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/.test(clock)) throw new Error("Enter full-day and half-day close times in Istanbul time.")
  return clock.length === 5 ? `${clock}:00` : clock
}

export function fxStockRequest(draft: FxStockDraft, snapshots: Snapshot[], catalog: ResearchContextCatalog): FxStockRequest {
  const snapshot = snapshots.find(item => item.snapshot_id === draft.snapshotId)
  if (!snapshot || !fxStockPriceMatches(snapshot)) throw new Error("Select a retained equity snapshot quoted in TRY per share.")
  const macro = catalog.macro_contexts.find(item => item.reference.key === draft.macroKey && item.mode === fxStockMacroMode(draft.descriptive))
  if (!macro) throw new Error("Select an FX context report for the chosen study mode.")
  const { bundles, selections } = matchingFxStockAttachments(catalog, macro)
  const macroBundle = bundles.find(item => item.reference.key === draft.bundleKey)
  const observed = selections.find(item => item.reference.key === draft.contextKey)
  if ((draft.bundleKey && !macroBundle) || (draft.contextKey && !observed)) throw new Error("Select attachments that match the retained FX cutoff and study mode.")
  const { start, currency, descriptive } = draft
  const as_of = canonicalInstant(macro.as_of, "Analysis cutoff")
  canonicalInstant(`${start}T00:00:00Z`, "Study start")
  if (start < snapshot.start || start < macro.start || start >= snapshot.end_exclusive) throw new Error("Choose a study start within both retained source intervals.")
  const minimum_pairs = Number(draft.minimumPairs)
  if (!/^\d+$/.test(draft.minimumPairs) || !Number.isSafeInteger(minimum_pairs) || minimum_pairs < 2) throw new Error("Enter a whole-number minimum of at least two pairs.")
  const assumed_full_close_time = descriptive ? closeTime(draft.fullClose) : null
  const assumed_half_close_time = descriptive ? closeTime(draft.halfClose) : null
  if (assumed_full_close_time && assumed_half_close_time && assumed_half_close_time >= assumed_full_close_time) throw new Error("Choose a half-day close earlier than the full-day close.")
  return {
    snapshot_id: snapshot.snapshot_id, macro_context: macro.reference,
    macro_bundle: macroBundle?.reference ?? null, context_selection: observed?.reference ?? null,
    parameters: { start, as_of, currency, minimum_pairs, assumed_full_close_time, assumed_half_close_time }, descriptive,
  }
}
