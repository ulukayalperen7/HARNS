import type { StudyOperationView } from "@/lib/desktop"
import { conversationStudyOrigin, canResumeOperation, operationLabel, operationReceiptMismatch, operationSnapshotIds, studyOperationTitles } from "@/lib/study-operations"

export function ChatStudyOperations({ operations, busyId, onCheck, onResume, onOpenRun, onDiscussRun }: { operations: StudyOperationView[]; busyId: string | null; onCheck: (view: StudyOperationView) => void; onResume: (view: StudyOperationView) => void; onOpenRun: (runId: string) => void; onDiscussRun: (runId: string) => void }) {
  if (!operations.length) return null
  return <div className="chat-study-results" aria-label="Studies requested in this conversation">{operations.map(view => {
    const operation = view.operation
    const runId = !operationReceiptMismatch(view) ? view.run?.run_id ?? null : null
    return <article key={operation.operation_id} className="study-result-card">
      <div className="study-result-heading"><strong>{studyOperationTitles[operation.kind]} study</strong><small title={operation.operation_id}>{operation.operation_id.slice(0, 8)}</small></div>
      <p className="study-result-headline">{operationLabel(view)}</p>
      <small className="chat-status">Cutoff {operation.request.parameters.as_of} · {operation.request.descriptive ? "Descriptive" : "Strict"} · Sources {operationSnapshotIds(operation.request).map(id => id.slice(0, 8)).join(", ")}</small>
      {view.error && <p className="chat-error">{view.error.message}</p>}
      <details><summary>Study details</summary><dl className="study-result-fields"><div><dt>Operation</dt><dd>{operation.operation_id}</dd></div><div><dt>Submitted request</dt><dd><code>{JSON.stringify(operation.request)}</code></dd></div>{view.financial_receipt && <div><dt>Financial receipt</dt><dd>{view.financial_receipt.run_id}</dd></div>}<div><dt>Originating turn</dt><dd>{conversationStudyOrigin(operation.origin)?.turn_id}</dd></div></dl></details>
      <div className="study-result-actions"><button type="button" className="text-button" disabled={busyId !== null} onClick={() => onCheck(view)}>{busyId === operation.operation_id ? "Checking…" : "Check status"}</button>{canResumeOperation(view) && <button type="button" className="text-button" disabled={busyId !== null} onClick={() => onResume(view)}>Resume study</button>}{runId && <><button type="button" className="text-button" onClick={() => onOpenRun(runId)}>Open report</button><button type="button" className="text-button" disabled={busyId !== null} onClick={() => onDiscussRun(runId)}>Discuss result</button></>}</div>
    </article>
  })}</div>
}
