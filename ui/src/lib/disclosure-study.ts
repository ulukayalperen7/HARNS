import { canonicalInstant } from "./retained-source.ts"
export { artifactReference as disclosureArtifactReference, canonicalInstant as disclosureInstant } from "./retained-source.ts"
import type { DisclosureAssumptions, DisclosureReactionRequest, IssuerEvidenceBinding, JsonObject, RetainedDisclosure, Snapshot } from "./desktop"

export const disclosureLimit = 64
export const disclosurePeerLimit = 6
export const maxDisclosureUploadBytes = 10 * 1024 * 1024
export type DisclosurePriceRole = "stock" | "index" | "peer"
type SelectedDisclosure = Pick<RetainedDisclosure, "ref"> & Partial<Omit<RetainedDisclosure, "ref">>
export type DisclosureDraft = {
  stock: string
  index: string
  peers: string[]
  filings: SelectedDisclosure[]
  issuerEvidence: IssuerEvidenceBinding[]
  asOf: string
  assumptions: DisclosureAssumptions
  compareIssuerPeriods: boolean
  descriptive: boolean
}
const emptyAssumptions: DisclosureAssumptions = { publication_timezone: "", full_close: "", half_close: "" }
export const initialDisclosureDraft: DisclosureDraft = { stock: "", index: "", peers: [], filings: [], issuerEvidence: [], asOf: "", assumptions: emptyAssumptions, compareIssuerPeriods: false, descriptive: false }

export function disclosureBundleDraft(request: DisclosureReactionRequest, records: RetainedDisclosure[]): DisclosureDraft {
  const [stock, index, ...peers] = request.snapshot_ids
  const { as_of, assumptions, compare_issuer_periods } = request.parameters
  return {
    stock, index, peers,
    filings: request.disclosure_refs.map(ref => ({ ...records.find(item => item.ref.key === ref.key), ref })),
    issuerEvidence: request.issuer_evidence, asOf: as_of, assumptions: assumptions ?? emptyAssumptions,
    compareIssuerPeriods: compare_issuer_periods, descriptive: false,
  }
}

export function parseDisclosureJson(input: string): JsonObject {
  let value: unknown
  try { value = JSON.parse(input) } catch { throw new Error("Paste a valid JSON object from the retained import.") }
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Paste a valid JSON object from the retained import.")
  return value as JsonObject
}

export function disclosureId(input: string): number {
  const id = Number(input)
  if (!/^[0-9]+$/.test(input) || !Number.isInteger(id) || id < 1 || id > 2147483647) throw new Error("Enter a positive KAP disclosure ID within the supported range.")
  return id
}

function closeTime(value: string): string {
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d)?$/.test(value)) throw new Error("Enter valid full-day and half-day close times.")
  return value.length === 5 ? `${value}:00` : value
}

export function disclosurePriceMatches(snapshot: Snapshot, role: DisclosurePriceRole): boolean {
  const expected = role === "index" ? "index-points" : "quote-per-share"
  return !snapshot.rejected && (snapshot.price_unit == null || snapshot.price_unit === expected)
}

export function disclosureStudyRequest(draft: DisclosureDraft, catalog: Snapshot[]): DisclosureReactionRequest {
  const { stock, index, peers, filings, issuerEvidence, descriptive } = draft
  const snapshot_ids = [stock, index, ...peers]
  const loaded = catalog.filter(snapshot => snapshot_ids.includes(snapshot.snapshot_id))
  if (peers.length < 2 || peers.length > disclosurePeerLimit || snapshot_ids.some(id => !id) || new Set(snapshot_ids).size !== snapshot_ids.length || loaded.some(snapshot => snapshot.rejected) || new Set(loaded.map(snapshot => snapshot.symbol)).size !== loaded.length) throw new Error("Select distinct accepted snapshots for the stock, index and two to six sector peers.")
  if (loaded.some(snapshot => !disclosurePriceMatches(snapshot, snapshot.snapshot_id === stock ? "stock" : snapshot.snapshot_id === index ? "index" : "peer"))) throw new Error("Use index-points for the index and quote-per-share prices for the stock and peers.")
  const disclosure_refs = filings.map(item => item.ref)
  const knownIds = filings.flatMap(item => item.disclosure_id === undefined ? [] : [item.disclosure_id])
  if (!filings.length || filings.length > disclosureLimit || new Set(disclosure_refs.map(ref => ref.key)).size !== filings.length || new Set(knownIds).size !== knownIds.length) throw new Error("Select one to 64 distinct retained KAP disclosures.")
  if (new Set(filings.flatMap(item => item.issuer_ref ? [item.issuer_ref] : [])).size > 1) throw new Error("Select disclosures for one KAP issuer.")
  if (issuerEvidence.length > filings.length || new Set(issuerEvidence.map(item => item.disclosure_id)).size !== issuerEvidence.length || new Set(issuerEvidence.map(item => item.issuer_ref)).size > 1 || (knownIds.length === filings.length && issuerEvidence.some(item => !knownIds.includes(item.disclosure_id)))) throw new Error("Bind each issuer manifest to a distinct selected disclosure and use one issuer reference.")
  if (draft.compareIssuerPeriods && !issuerEvidence.length) throw new Error("Choose at least one issuer attachment to request comparable-period checks.")
  let assumptions = null
  if (descriptive) {
    const publication_timezone = draft.assumptions.publication_timezone.trim()
    if (!publication_timezone) throw new Error("Enter an IANA timezone for the displayed filing clocks.")
    const full_close = closeTime(draft.assumptions.full_close)
    const half_close = closeTime(draft.assumptions.half_close)
    if (half_close >= full_close) throw new Error("The half-day close must be earlier than the full-day close.")
    assumptions = { publication_timezone, full_close, half_close }
  }
  return {
    snapshot_ids, disclosure_refs, descriptive,
    issuer_evidence: issuerEvidence.map(item => ({ ...item, assumed_available_at: canonicalInstant(item.assumed_available_at, "Issuer availability") })),
    parameters: { as_of: canonicalInstant(draft.asOf, "Analysis cutoff"), assumptions, compare_issuer_periods: draft.compareIssuerPeriods },
  }
}
