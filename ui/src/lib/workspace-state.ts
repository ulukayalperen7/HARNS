import type { SelectedEvidence, StudyResult } from "./research-workspace"

export function addEvidence(current: SelectedEvidence[], item: SelectedEvidence): { evidence: SelectedEvidence[]; error: string } {
  if (current.some(existing => existing.kind === item.kind && existing.id === item.id)) return { evidence: current, error: "" }
  if (current.length >= 4) return { evidence: current, error: "Select up to four sources or runs. Remove one to add another." }
  return { evidence: [...current, structuredClone(item)], error: "" }
}

export function retainStudyResult(current: StudyResult[], result: StudyResult): StudyResult[] {
  if (current.some(existing => existing.conversation_id === result.conversation_id && existing.report.view.run.run_id === result.report.view.run.run_id)) return current
  return [...current, structuredClone(result)]
}
