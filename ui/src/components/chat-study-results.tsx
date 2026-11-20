import type { StudyResult } from "@/lib/research-workspace"
import { describeStudyResult, shortId } from "@/lib/chat-evidence"

/** Saved study-result cards for the current conversation, with truthful run identities. */
export function ChatStudyResults({ results, onOpenRun, onDiscussResult }: { results: StudyResult[]; onOpenRun: (runId: string) => void; onDiscussResult: (result: StudyResult) => void }) {
  if (!results.length) return null
  return <div className="chat-study-results" aria-label="Saved study results from this conversation">
    {results.map(result => {
      const card = describeStudyResult(result)
      return <article key={`${card.handoffId}:${card.runId}`} className="study-result-card">
        <div className="study-result-heading">
          <strong>{card.kindLabel}</strong>
          <span className={`status-badge ${card.badgeClass}`}>{card.stateLabel}</span>
        </div>
        <p className="study-result-headline">{card.headline}</p>
        <p className="chat-status">{card.assessmentLabel} · As of {String(result.parameters.as_of ?? "unspecified")} · Explanation unverified</p>
        <details><summary>Study details</summary>
        <dl className="study-result-fields">
          <div><dt>Calculation assessment</dt><dd>{card.assessmentLabel}</dd></div>
          <div><dt>Snapshot</dt><dd title={card.snapshotId}>{shortId(card.snapshotId)}</dd></div>
          <div><dt>Submitted parameters</dt><dd><code>{JSON.stringify(result.parameters)}</code></dd></div>
          <div><dt>Run</dt><dd title={card.runId}>{shortId(card.runId)}</dd></div>
          <div><dt>Originating turn</dt><dd title={card.turnId}>{shortId(card.turnId)}</dd></div>
        </dl>
        </details>
        {card.runId && <div className="study-result-actions">
          <button type="button" className="text-button" aria-label={`Open report for run ${card.runId}`} onClick={() => onOpenRun(card.runId)}>Open report</button>
          <button type="button" className="text-button" aria-label={`Discuss result ${card.runId}`} onClick={() => onDiscussResult(result)}>Discuss result</button>
        </div>}
      </article>
    })}
  </div>
}
