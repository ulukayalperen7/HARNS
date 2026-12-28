import type { JsonValue, ResearchView, Snapshot } from "./desktop"

const titles: Record<string, string> = {
  weekday: "Weekday patterns",
  "technical-events": "Technical events",
  "catch-up": "Sector catch-up",
  "disclosure-reaction": "Disclosure reactions",
  "fx-stock": "FX and stock",
}

const assessments: Record<string, string> = {
  SUPPORTED: "Supported",
  WEAKLY_SUPPORTED: "Weakly supported",
  CONTRADICTED: "Contradicted",
  INCONCLUSIVE: "Inconclusive",
  BLOCKED_BY_DATA_QUALITY: "Blocked by data quality",
}

export function reportTitle(kind: string | null) {
  return kind ? (Object.hasOwn(titles, kind) ? titles[kind] : "Research report") : "Research report"
}

export function reportAssessment(value: string | null) {
  return value ? (Object.hasOwn(assessments, value) ? assessments[value] : "See report") : "Not assessed"
}

export function reportDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.valueOf()) ? "Date unavailable" : new Intl.DateTimeFormat("en", {
    dateStyle: "medium", timeZone: "UTC",
  }).format(date)
}

export function record(value: JsonValue | undefined) {
  return value && typeof value === "object" && !Array.isArray(value) ? value : null
}

export function text(value: JsonValue | undefined) {
  return typeof value === "string" ? value : null
}

export function strings(value: JsonValue | undefined) {
  return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : []
}

export function readableStatus(value: string) {
  return /^[\w]+$/.test(value)
    ? value.replaceAll("_", " ").toLowerCase().replace(/^./, first => first.toUpperCase())
    : value
}

export function reportConclusion(view: ResearchView) {
  const assessment = text(view.run.assessment) ?? text(view.result?.assessment)
  if (assessment === "BLOCKED_BY_DATA_QUALITY" || view.analytical_state === "ANALYSIS_UNSAFE") {
    return "The study could not support a financial conclusion under the required checks."
  }
  if (!view.result) return "No financial result is available for this run."
  switch (assessment) {
    case "SUPPORTED": return "The result supports the tested hypothesis for the selected data and period."
    case "WEAKLY_SUPPORTED": return "The result offers weak support for the tested hypothesis."
    case "CONTRADICTED": return "The result contradicts the tested hypothesis."
    case "INCONCLUSIVE": return "The saved analysis is inconclusive. Use the measurements and source limitations when interpreting it."
    default: return "The saved report contains the financial result and its supporting data."
  }
}

export function formatMeasurement(value: JsonValue | undefined) {
  if (value == null) return "Unavailable"
  if (typeof value === "number" || (typeof value === "string" && /^-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$/.test(value))) {
    const number = Number(value)
    if (Number.isFinite(number) && (number !== 0 || /^-?0+(?:\.0+)?(?:[eE][+-]?\d+)?$/.test(String(value)))) {
      return new Intl.NumberFormat("en", { maximumSignificantDigits: 8, notation: number !== 0 && Math.abs(number) < 0.00001 ? "scientific" : "standard" }).format(number)
    }
  }
  return typeof value === "object" ? JSON.stringify(value) : String(value)
}

export function reportSources(view: ResearchView, snapshots: Snapshot[]) {
  const source = record(view.source_run)
  const request = record(view.request)
  const ids = [...new Set([
    ...strings(source?.snapshot_ids),
    ...strings(request?.snapshot_ids),
    ...(typeof request?.snapshot_id === "string" ? [request.snapshot_id] : []),
  ])]
  const records = ids.flatMap(id => snapshots.filter(snapshot => snapshot.snapshot_id === id))
  return { records, missing: ids.length - records.length }
}

export function measuredCounts(completed: JsonValue | undefined, positives: (JsonValue | undefined)[]) {
  if (typeof completed !== "number" || !Number.isSafeInteger(completed) || completed <= 0) return null
  if (!positives.every((value): value is number =>
    typeof value === "number" && Number.isSafeInteger(value) && value >= 0 && value <= completed)) return null
  return { completed, positives }
}
