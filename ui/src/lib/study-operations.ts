import type { ResearchReport, StudyOperationKind, StudyOperationOrigin, StudyOperationRequest, StudyOperationView } from "./desktop"

export type StudySubmission = { submission_id: string; kind: StudyOperationKind; request: StudyOperationRequest; origin: StudyOperationOrigin | null; operation_id: string | null; attempt_id: string | null }
export const studyOperationTitles: Record<StudyOperationKind, string> = { weekday: "Weekday", technical: "Technical", "catch-up": "Catch-up", "disclosure-reaction": "Disclosure reaction", "fx-stock": "FX and stock" }
export function operationSnapshotIds(request: StudyOperationRequest): string[] {
  return "snapshot_ids" in request ? request.snapshot_ids : [request.snapshot_id]
}
function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`
  if (value && typeof value === "object") return `{${Object.entries(value).sort(([a], [b]) => a.localeCompare(b)).map(([key, item]) => `${JSON.stringify(key)}:${canonical(item)}`).join(",")}}`
  return JSON.stringify(value)
}
function immutable<T>(value: T): T {
  if (value && typeof value === "object") { for (const child of Object.values(value)) immutable(child); Object.freeze(value) }
  return value
}
export function createStudySubmission(submission_id: string, kind: StudyOperationKind, request: StudyOperationRequest, origin: StudyOperationOrigin | null): StudySubmission {
  return immutable(structuredClone({ submission_id, kind, request, origin, operation_id: null, attempt_id: null }))
}
export function acceptStudyOperation(submission: StudySubmission, view: StudyOperationView): StudySubmission {
  const operation = view.operation
  if (operation.submission_id !== submission.submission_id || operation.kind !== submission.kind || canonical(operation.request) !== canonical(submission.request) || canonical(operation.origin) !== canonical(submission.origin) || (submission.operation_id !== null && submission.operation_id !== operation.operation_id) || (submission.attempt_id !== null && submission.attempt_id !== operation.attempt_id)) throw new Error("Operation receipt does not match the submitted request. Preserve its identity and check History.")
  return immutable({ ...submission, operation_id: operation.operation_id, attempt_id: operation.attempt_id })
}
export function sameMountOrigin(submission: StudySubmission | null, view: StudyOperationView): boolean {
  if (!submission?.origin) return false
  try { acceptStudyOperation(submission, view); return true } catch { return false }
}
export function operationReceiptMismatch(view: StudyOperationView): boolean {
  const receipt = view.financial_receipt
  if (view.signal && view.signal.operation_id !== view.operation.operation_id) return true
  const expected = operationSnapshotIds(view.operation.request)
  if (receipt && (receipt.snapshot_ids.length !== expected.length || expected.some((id, index) => receipt.snapshot_ids[index] !== id))) return true
  return Boolean(view.report && (!view.run || canonical(view.run) !== canonical(view.report.view.run)))
}
export function operationReport(view: StudyOperationView): ResearchReport | null {
  return view.status === "RETAINED" && !operationReceiptMismatch(view) ? view.report : null
}
export function canResumeOperation(view: StudyOperationView): boolean {
  if (operationReceiptMismatch(view)) return false
  if (view.run && ["FAILED", "CANCELLED", "REJECTED", "CLOSED", "HUMAN_REVIEW_PENDING"].includes(view.run.state)) return false
  return view.status === "PREPARED" || view.status === "NEEDS_RECONCILIATION"
}
export function operationLabel(view: StudyOperationView): string {
  if (operationReceiptMismatch(view)) return "Receipt mismatch · check status"
  if (view.status === "UNVERIFIED") return "Unverified · outcome unknown"
  if (view.status === "CANCELLED_BEFORE_DISPATCH") return "Cancelled before dispatch"
  if (view.financial_receipt && view.status === "NEEDS_RECONCILIATION") return "Financial result retained · needs reconciliation"
  if (view.run) return `${view.status === "RETAINED" ? "Retained" : "Needs reconciliation"} · ${view.run.state.replaceAll("_", " ").toLowerCase()}${typeof view.run.assessment === "string" ? ` · ${view.run.assessment.replaceAll("_", " ").toLowerCase()}` : ""}`
  if (view.financial_receipt && !view.report) return "Financial result retained · report not loaded"
  return view.status === "PREPARED" ? "Prepared · not dispatched" : view.status === "RETAINED" ? "Retained" : "Needs reconciliation · outcome unknown"
}

export function mergeStudyOperation(prior: StudyOperationView | undefined, next: StudyOperationView): StudyOperationView {
  if (!prior || prior.operation.operation_id !== next.operation.operation_id) return next
  const sameIdentity = prior.operation.attempt_id === next.operation.attempt_id && canonical(prior.operation.request) === canonical(next.operation.request)
  if (!sameIdentity) return next
  if (next.metadata_only && prior.status === "UNVERIFIED" && next.status !== "UNVERIFIED") {
    return { ...next, status: prior.status, error: prior.error,
      financial_receipt: next.financial_receipt ?? prior.financial_receipt, report: null }
  }
  const retainedReport = prior.report && next.run && canonical(prior.report.view.run) === canonical(next.run) ? prior.report : null
  return { ...next, financial_receipt: next.financial_receipt ?? prior.financial_receipt,
    report: next.report ?? (next.status === "RETAINED" && !operationReceiptMismatch(next) ? retainedReport : null) }
}

export function conversationStudyOrigin(origin: StudyOperationOrigin | null) {
  return origin && "conversation_id" in origin ? origin : null
}
