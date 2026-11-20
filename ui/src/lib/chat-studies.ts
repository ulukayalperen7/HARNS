import type { ChatStudyConfiguration, ChatStudyScope, StudyOperationView } from "./desktop"
import type { SelectedEvidence, StudyKind } from "./research-workspace"
import { mergeStudyOperation } from "./study-operations.ts"

export type ChatStudyDraft = { enabled: boolean; kind: StudyKind; start: string; split: string; as_of: string; descriptive: boolean; per_side_cost_bps: string }
export function captureStudyConfiguration(draft: ChatStudyDraft, evidence: SelectedEvidence[]): ChatStudyConfiguration | undefined {
  if (!draft.enabled) return undefined
  const snapshots = evidence.filter(item => item.kind === "snapshot")
  if (snapshots.length !== 1 || !snapshots[0].snapshot || snapshots[0].snapshot.rejected) throw new Error("Analysis requires one accepted snapshot selected in this conversation.")
  const snapshot = snapshots[0].snapshot
  for (const value of [draft.start, draft.split, draft.as_of]) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || !Number.isFinite(Date.parse(`${value}T00:00:00Z`)) || new Date(`${value}T00:00:00Z`).toISOString().slice(0, 10) !== value) throw new Error("Enter valid analysis start, split and cutoff dates.")
  }
  if (!(snapshot.start <= draft.start && draft.start < draft.split && draft.split <= draft.as_of && draft.as_of < snapshot.end_exclusive)) throw new Error("Dates must fit the selected source: start before split, split at or before cutoff, cutoff before source end.")
  const common = { snapshot_id: snapshot.snapshot_id, start: draft.start, split: draft.split, as_of: draft.as_of, descriptive: draft.descriptive }
  if (draft.kind === "technical") return Object.freeze({ ...common, kind: "technical", preset: "technical-catalog:1" })
  const cost = draft.per_side_cost_bps.trim()
  if (!/^\d+(?:\.\d+)?$/.test(cost) || !Number.isFinite(Number(cost))) throw new Error("Enter an explicit non-negative cost per side in basis points, including 0 if intended.")
  return Object.freeze({ ...common, kind: "weekday", per_side_cost_bps: cost.replace(/^0+(?=\d)/, "") })
}
export function operationMatchesScope(view: StudyOperationView, scope: ChatStudyScope): boolean {
  const operation = view.operation
  const origin = operation.origin
  const request = operation.request
  return Boolean(origin && "conversation_id" in origin && origin.conversation_id === scope.origin.conversation_id && origin.turn_id === scope.origin.turn_id && operation.kind === scope.kind && "snapshot_id" in request && request.snapshot_id === scope.snapshot_id && request.descriptive === scope.descriptive && request.parameters.start === scope.start && "split" in request.parameters && request.parameters.split === scope.split && request.parameters.as_of === scope.as_of && (scope.kind !== "weekday" || ("per_side_cost_bps" in request.parameters && request.parameters.per_side_cost_bps === scope.per_side_cost_bps)))
}
export function retainChatOperation(current: StudyOperationView[], view: StudyOperationView): StudyOperationView[] {
  const prior = current.find(item => item.operation.operation_id === view.operation.operation_id)
  return [...current.filter(item => item.operation.operation_id !== view.operation.operation_id), mergeStudyOperation(prior, view)]
}
