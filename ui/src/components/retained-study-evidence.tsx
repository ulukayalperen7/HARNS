import { useCallback, useEffect, useState } from "react"
import { RetainedStudyInterpretation } from "@/components/retained-study-interpretation"
import { desktopError, getDesktopBridge, unwrapDesktop, type ResearchReport, type StoredStudyEvidence, type StudyEvidenceRow } from "@/lib/desktop"

type EvidenceState =
  | { status: "loading" | "committing" | "uncommitted" }
  | { status: "committed"; entry: StoredStudyEvidence }
  | { status: "error"; message: string }

const roleLabels: Record<StudyEvidenceRow["role"], string> = {
  supporting: "Supporting",
  contradicting: "Contradicting",
  context: "Context",
}

export function RetainedStudyEvidence({ runId, financialRunId, reportDigest, closingReviewId, onClosed }: {
  runId: string; financialRunId: string; reportDigest: string; closingReviewId?: string
  onClosed: (report: ResearchReport) => void
}) {
  const [state, setState] = useState<EvidenceState>({ status: "loading" })
  const request = useCallback(async (action: "read" | "commit"): Promise<EvidenceState> => {
    const committing = action === "commit"
    try {
      const api = getDesktopBridge()
      if (!api?.get_study_evidence || !api.commit_study_evidence) {
        throw new Error("Study evidence requires a compatible desktop app.")
      }
      const payload = { run_id: runId }
      const entry = committing
        ? await unwrapDesktop(api.commit_study_evidence(payload))
        : await unwrapDesktop(api.get_study_evidence(payload))
      if (committing && entry === null) throw new Error("No saved evidence receipt was returned.")
      if (entry && (entry.binding.run_id !== runId || entry.bundle.run_id !== runId
        || entry.binding.policy_id !== entry.bundle.policy_id || entry.binding.policy_version !== entry.bundle.policy_version
        || !entry.bundle.evidence.length || entry.bundle.evidence.some(row =>
          row.source_refs.financial_run_id !== financialRunId || row.source_refs.report.digest !== reportDigest))) {
        throw new Error("Study evidence does not match this retained report.")
      }
      return entry ? { status: "committed", entry } : { status: "uncommitted" }
    } catch (error) {
      return { status: "error", message: desktopError(error) }
    }
  }, [runId, financialRunId, reportDigest])

  useEffect(() => {
    let active = true
    void request("read").then(result => { if (active) setState(result) })
    return () => { active = false }
  }, [request])

  const busy = state.status === "loading" || state.status === "committing"
  const actionLabel = {
    loading: "Checking evidence…",
    committing: "Committing evidence…",
    uncommitted: "Commit study evidence",
    committed: "Reload evidence",
    error: "Check saved evidence",
  }[state.status]

  return <section className="surface retained-study-evidence" aria-label="Study evidence">
    <div className="section-heading">
      <h3>Study evidence</h3>
      <button type="button" className="secondary-button" aria-disabled={busy} onClick={() => {
        if (busy) return
        const committing = state.status === "uncommitted"
        setState({ status: committing ? "committing" : "loading" })
        void request(committing ? "commit" : "read").then(setState)
      }}>{actionLabel}</button>
    </div>
    <p>Descriptive FX and stock measurements with pinned sources and caveats.</p>
    <p role="status">{state.status === "uncommitted" ? "No evidence has been committed for this run."
      : state.status === "committed" ? `${state.entry.bundle.evidence.length} evidence rows committed.` : ""}</p>
    {state.status === "error" && <p className="notice is-error" role="alert">{state.message}</p>}
    {state.status === "committed" && <EvidenceBundle entry={state.entry} closingReviewId={closingReviewId} onClosed={onClosed} />}
  </section>
}

function EvidenceBundle({ entry, closingReviewId, onClosed }: {
  entry: StoredStudyEvidence; closingReviewId?: string; onClosed: (report: ResearchReport) => void
}) {
  const { binding, bundle } = entry
  const bridge = getDesktopBridge()
  return <>
    <p>The hypothesis is positive co-movement between FX and stock returns on paired sessions.</p>
    {bridge?.get_study_interpretation && bridge.start_study_interpretation &&
      <RetainedStudyInterpretation key={bundle.bundle_id} runId={bundle.run_id} bundleId={bundle.bundle_id}
        closingReviewId={closingReviewId} onClosed={onClosed} />}
    <div className="table-wrap" tabIndex={0} role="region" aria-label="Committed study evidence rows">
      <table className="data-table">
        <thead><tr><th scope="col">Role</th><th scope="col">Measurement</th><th scope="col">Value and unit</th><th scope="col">Period and sample</th><th scope="col">Source</th></tr></thead>
        <tbody>{bundle.evidence.map(row => <tr key={row.evidence_id}>
          <td>{roleLabels[row.role]}</td>
          <td><strong>{row.label}</strong></td>
          <td>{row.value}<small>{row.unit}</small></td>
          <td>{row.period.start} to {row.period.end}<small>{row.sample_count} paired sessions</small></td>
          <td><details><summary>Source references<span className="screen-reader-only"> for {row.label}</span></summary><dl>
            <dt>Report SHA-256</dt><dd className="source-id">{row.source_refs.report.digest}</dd>
            <dt>Report locator</dt><dd className="source-id">{row.artifact_locator}</dd>
            <dt>Financial run</dt><dd className="source-id">{row.source_refs.financial_run_id}</dd>
            <dt>Stock snapshot</dt><dd className="source-id">{row.source_refs.stock_snapshot_id}</dd>
            <dt>FX context SHA-256</dt><dd className="source-id">{row.source_refs.macro_context.digest}</dd>
            <dt>Calendar</dt><dd>{row.source_refs.calendar.calendar_id}</dd>
            <dt>Calendar SHA-256</dt><dd className="source-id">{row.source_refs.calendar.digest}</dd>
          </dl></details></td>
        </tr>)}</tbody>
      </table>
    </div>
    <h4>Caveats</h4>
    <ul>{bundle.caveats.map(caveat => <li key={caveat.caveat_id}>{caveat.label}</li>)}</ul>
    <details>
      <summary>Evidence record</summary>
      <dl className="detail-grid">
        <div><dt>Bundle</dt><dd className="source-id">{bundle.bundle_id}</dd></div>
        <div><dt>Evidence policy</dt><dd className="source-id">{bundle.policy_id} · {bundle.policy_version}</dd></div>
        <div><dt>Study cutoff</dt><dd><time dateTime={bundle.as_of}>{bundle.as_of}</time></dd></div>
        <div><dt>Committed at</dt><dd><time dateTime={binding.selected_at}>{binding.selected_at}</time></dd></div>
        <div><dt>Evidence SHA-256</dt><dd className="source-id">{binding.evidence.digest}</dd></div>
      </dl>
    </details>
  </>
}
