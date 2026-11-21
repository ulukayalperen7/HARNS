import type { JsonObject, JsonValue, ResearchView, StoredStudyEvidence, StoredStudyInterpretation, StudyEvidenceRow } from "./desktop"

export type StudyEvidencePolicy = {
  evidencePolicyId: string
  followup: boolean
  eligible: (result: JsonObject) => boolean
}

function object(value: JsonValue | undefined) { return value && typeof value === "object" && !Array.isArray(value) ? value : null }

// Mirrors the Python evidence policy registry, keyed by run policy name. Python remains authoritative on commit.
export const studyEvidencePolicies: Record<string, StudyEvidencePolicy> = {
  fx_stock_analysis: {
    evidencePolicyId: "fx_stock_descriptive_measurement",
    followup: true,
    eligible: result => {
      const pairs = object(result.measurements)?.pair_count
      return result.mode === "descriptive_assumed_latest_vintage" && typeof pairs === "number" && pairs > 0
    },
  },
  weekday_analysis: {
    evidencePolicyId: "weekday_descriptive_measurement",
    followup: false,
    eligible: result => result.mode === "descriptive_latest_vintage",
  },
  technical_analysis: {
    evidencePolicyId: "technical_descriptive_measurement",
    followup: false,
    eligible: result => result.mode === "descriptive_latest_vintage",
  },
  catchup_analysis: {
    evidencePolicyId: "catchup_descriptive_measurement",
    followup: false,
    eligible: result => result.mode === "descriptive_latest_vintage",
  },
  disclosure_reaction_analysis: {
    evidencePolicyId: "disclosure_reaction_descriptive_measurement",
    followup: false,
    eligible: result => result.mode === "descriptive_assumed_time_latest_vintage",
  },
}

export function studyEvidencePolicy(view: ResearchView): StudyEvidencePolicy | null {
  const runPolicy = object(view.run.policy)
  const name = runPolicy?.name
  const policy = typeof name === "string" && Object.hasOwn(studyEvidencePolicies, name) ? studyEvidencePolicies[name] : null
  const assessment = view.run.assessment ?? view.result?.assessment
  if (!policy || runPolicy?.version !== "1"
    || (view.run.state !== "HUMAN_REVIEW_PENDING" && view.run.state !== "CLOSED")
    || assessment !== "INCONCLUSIVE" || view.point_in_time_eligible !== false
    || !view.result || !policy.eligible(view.result)) return null
  return policy
}

const acronyms: Record<string, string> = { fx: "FX", ohlc: "OHLC" }

export function readableId(id: string): string {
  const text = id.split(":").map(part => part.split("_").filter(Boolean)
    .map(word => acronyms[word.toLowerCase()] ?? word).join(" ")).join(" · ")
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function evidenceRowLabel(row: StudyEvidenceRow): string {
  if (row.label) return row.label
  const prefix = typeof row.period === "string" ? `${row.period}:` : null
  return readableId(prefix && row.claim_id.startsWith(prefix) ? row.claim_id.slice(prefix.length) : row.claim_id)
}

export function evidencePeriod(row: StudyEvidenceRow): string {
  if (typeof row.period === "string") return readableId(row.period)
  if (row.period) return `${row.period.start} to ${row.period.end}`
  return row.horizon === undefined ? "" : `${row.horizon}-session horizon`
}

const roleOrder: StudyEvidenceRow["role"][] = ["supporting", "contradicting", "context"]

export function evidenceRoleGroups(rows: StudyEvidenceRow[]) {
  return roleOrder.map(role => ({ role, rows: rows.filter(row => row.role === role) })).filter(group => group.rows.length)
}

export function evidenceCaveats(bundle: StoredStudyEvidence["bundle"]): { id: string; label: string }[] {
  const caveats = (bundle.caveats ?? []).map(caveat => typeof caveat === "string"
    ? { id: caveat, label: readableId(caveat) }
    : { id: caveat.caveat_id, label: caveat.label })
  const context = bundle.required_context
  const warnings = [...(context?.warnings ?? []), ...(context?.measurement_warnings ?? [])]
  for (const warning of warnings) {
    if (!caveats.some(caveat => caveat.id === warning)) caveats.push({ id: warning, label: readableId(warning) })
  }
  return caveats
}

export function sourceReferenceEntries(refs: StudyEvidenceRow["source_refs"]): [string, string][] {
  const entries: [string, string][] = []
  for (const [key, value] of Object.entries(refs)) {
    const name = readableId(key.replace(/_id$/, ""))
    if (typeof value === "string") entries.push([name, value])
    else if (Array.isArray(value)) entries.push([name, value.filter(item => typeof item === "string").join(", ")])
    else if (value && typeof value === "object") {
      for (const [field, item] of Object.entries(value)) {
        if (typeof item === "string" && field !== "key" && field !== "digest") {
          entries.push([field === `${key}_id` ? name : `${name} ${readableId(field).toLowerCase()}`, item])
        }
      }
      if (typeof value.digest === "string") entries.push([`${name} SHA-256`, value.digest])
    }
  }
  return entries
}

type VerifiedInterpretation = Extract<StoredStudyInterpretation, { state: "verified" }>["interpretation"]

export function interpretationConclusion(interpretation: VerifiedInterpretation): [string, string][] {
  if (typeof interpretation.endpoint_vs_window === "string") {
    const labels: Record<string, string> = {
      within_window_more: "At least one horizon had more within-window gains than endpoint gains",
      equal: "Equal counts of within-window and endpoint gains",
      unavailable: "No completed windows",
    }
    return [["Positive closes across completed horizons", labels[interpretation.endpoint_vs_window] ?? readableId(interpretation.endpoint_vs_window)]]
  }
  return Object.entries(interpretation).filter(([key]) => key !== "summary" && key !== "verification")
    .map(([key, value]) => [readableId(key), typeof value === "string" ? readableId(value) : JSON.stringify(value)])
}
