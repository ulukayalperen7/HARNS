import { useCallback, useEffect, useRef, useState } from "react"
import { StudyReviewPanel } from "@/components/study-review-panel"
import { desktopError, getDesktopBridge, unwrapDesktop, type ResearchReport, type StoredStudyInterpretation } from "@/lib/desktop"
import { interpretationConclusion } from "@/lib/study-evidence"

type State = {
  phase: "loading" | "running" | "ready" | "error"
  entry: StoredStudyInterpretation | null
  error?: string
}

const outcomeLabels = {
  verified: "Verified against the saved evidence.",
  rejected: "The model output failed verification. No interpretation was approved.",
  runtime_failed: "The local model could not complete the attempt. Check the model in Settings and start a new attempt.",
  unresolved: "This attempt has no saved outcome. Refresh to check whether it has finished.",
}

export function RetainedStudyInterpretation({ runId, bundleId, closingReviewId, onClosed }: {
  runId: string; bundleId: string; closingReviewId?: string; onClosed: (report: ResearchReport) => void
}) {
  const [state, setState] = useState<State>({ phase: "loading", entry: null })
  const [pendingAttempt, setPendingAttempt] = useState<string | null>(null)
  const active = useRef(false)

  const request = useCallback(async (attemptId: string | null) => {
    const api = getDesktopBridge()
    if (!api?.get_study_interpretation || !api.start_study_interpretation) {
      throw new Error("Study interpretation requires a compatible desktop app.")
    }
    const entry = attemptId
      ? await unwrapDesktop(api.start_study_interpretation({ run_id: runId, attempt_id: attemptId }))
      : await unwrapDesktop(api.get_study_interpretation({ run_id: runId }))
    if ((attemptId && entry?.attempt_id !== attemptId) || (entry && (entry.run_id !== runId
      || (entry.state === "verified" && entry.interpretation.verification.bundle_id !== bundleId)))) {
      throw new Error("The interpretation does not match the selected evidence.")
    }
    return entry
  }, [runId, bundleId])

  useEffect(() => {
    let mounted = true
    void request(null).then(
      entry => { if (mounted) setState({ phase: "ready", entry }) },
      error => { if (mounted) setState({ phase: "error", entry: null, error: desktopError(error) }) },
    )
    return () => { mounted = false }
  }, [request])

  function act(generate: boolean) {
    if (active.current || busy) return
    active.current = true
    const attemptId = generate ? pendingAttempt ?? crypto.randomUUID() : null
    if (attemptId) setPendingAttempt(attemptId)
    setState(previous => ({ ...previous, phase: generate ? "running" : "loading", error: undefined }))
    void request(attemptId).then(
      entry => {
        setPendingAttempt(previous => entry?.attempt_id === previous ? null : previous)
        setState({ phase: "ready", entry })
      },
      error => setState(previous => ({ ...previous, phase: "error", error: desktopError(error) })),
    ).finally(() => { active.current = false })
  }

  const { entry, phase } = state
  const busy = phase === "loading" || phase === "running"
  const status = phase === "running" ? "Running the study model and checking its output…"
    : phase === "loading" ? "Checking saved interpretation…"
    : entry?.state === "runtime_failed" && entry.reason === "remote_model_request_failed"
      ? "The remote model could not complete the attempt. Check endpoint access and the served adapter."
    : entry?.state === "runtime_failed" && entry.model.runtime === "windows_transformers_cpu_fp32"
      ? "The Windows study worker could not complete the attempt. Check the local study runtime and model files, then start a new attempt."
    : entry ? outcomeLabels[entry.state] : phase === "ready" ? "No interpretation has been saved." : ""
  const generateLabel = pendingAttempt ? "Retry request"
    : entry ? "Start new attempt" : "Generate interpretation"

  return <section className="retained-study-interpretation" aria-label="Study interpretation">
    <div className="section-heading">
      <h4>Study interpretation</h4>
      <div className="interpretation-actions">
        {(entry || phase === "error") && <button type="button" className="text-button"
          aria-disabled={busy} onClick={() => act(false)}>Refresh status</button>}
        {entry?.state !== "verified" && <button type="button" className="secondary-button"
          aria-disabled={busy} onClick={() => act(true)}>{generateLabel}</button>}
      </div>
    </div>
    {entry?.state === "verified" && <>
      <p className="interpretation-summary">{entry.interpretation.summary}</p>
      <dl className="detail-grid">{interpretationConclusion(entry.interpretation).map(([name, value]) =>
        <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
    </>}
    <p role="status">{status}</p>
    {state.error && <p className="notice is-error" role="alert">{state.error}</p>}
    {entry && <details>
      <summary>Attempt details</summary>
      <dl className="detail-grid">
        <div><dt>Attempt</dt><dd className="source-id">{entry.attempt_id}</dd></div>
        <div><dt>Started</dt><dd><time dateTime={entry.created_at}>{entry.created_at}</time></dd></div>
        <div><dt>Model</dt><dd className="source-id">{entry.model.model_id}</dd></div>
        <div><dt>Study model</dt><dd>{entry.model.adapter_sha256 ? "Course adapter" : "Base"}</dd></div>
        {entry.model.adapter_sha256 && <div><dt>Adapter SHA-256</dt><dd className="source-id">{entry.model.adapter_sha256}</dd></div>}
        <div><dt>Revision</dt><dd className="source-id">{entry.model.revision}</dd></div>
        <div><dt>Request SHA-256</dt><dd className="source-id">{entry.request.digest}</dd></div>
        {entry.state === "verified" && entry.interpretation.verification.claims && <div><dt>Checked evidence</dt><dd>
          {entry.interpretation.verification.claims.length} measurements · {entry.interpretation.verification.caveat_ids?.length ?? 0} caveats
        </dd></div>}
      </dl>
    </details>}
    {entry && getDesktopBridge()?.get_study_reviews && <StudyReviewPanel
      key={entry.attempt_id} runId={runId} attemptId={entry.state === "verified" ? entry.attempt_id : null}
      closingReviewId={closingReviewId} onClosed={onClosed}
    />}
  </section>
}
