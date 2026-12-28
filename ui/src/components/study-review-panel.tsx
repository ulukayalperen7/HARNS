import { useApplication } from "@/lib/application-client"
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react"
import { desktopError, unwrapDesktop, type ResearchReport, type ReviewDisposition, type StoredStudyReview, type StudyReviewHistory, type StudyReviewRequest } from "@/lib/desktop"

const labels: Record<ReviewDisposition, string> = {
  ACCEPT: "Accept",
  REJECT: "Reject",
  REQUEST_MORE_ANALYSIS: "Request more analysis",
}

function ReviewDetails({ review, closedWith }: { review: StoredStudyReview; closedWith: boolean }) {
  return <div className="study-review-entry">
    <strong>{labels[review.disposition]}</strong>
    <p>{review.note}</p>
    {closedWith && <p>Run closed with this review.</p>}
    <small>{review.reviewer} · <time dateTime={review.at}>{review.at.slice(0, 10)} {review.at.slice(11, 16)} UTC</time></small>
    <details>
      <summary>Review references</summary>
      <dl className="detail-grid">
        <div><dt>Review</dt><dd className="source-id">{review.review_id}</dd></div>
        <div><dt>Interpretation attempt</dt><dd className="source-id">{review.attempt_id}</dd></div>
        <div><dt>Interpretation result SHA-256</dt><dd className="source-id">{review.interpretation_result_digest}</dd></div>
        {review.previous_review_id && <div><dt>Previous review</dt><dd className="source-id">{review.previous_review_id}</dd></div>}
      </dl>
    </details>
  </div>
}

export function StudyReviewPanel({ runId, attemptId, closingReviewId, onClosed }: {
  runId: string; attemptId: string | null; closingReviewId?: string; onClosed: (report: ResearchReport) => void
}) {
  const { getClient } = useApplication()
  const [history, setHistory] = useState<StudyReviewHistory | null>(null)
  const [disposition, setDisposition] = useState<ReviewDisposition | "">("")
  const [note, setNote] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string>()
  const [saved, setSaved] = useState(false)
  const active = useRef(false)
  const pending = useRef<StudyReviewRequest | null>(null)
  const latest = history?.reviews[0]

  const read = useCallback(async () => {
    const api = getClient()
    if (!api?.get_study_reviews) throw new Error("Review history requires a compatible desktop app.")
    const result = await unwrapDesktop(api.get_study_reviews({ run_id: runId }))
    if (result.reviews.some(review => review.run_id !== runId)) throw new Error("Review history belongs to a different study.")
    return result
  }, [runId, getClient])

  useEffect(() => {
    let mounted = true
    void read().then(
      result => { if (mounted) setHistory(result) },
      failure => { if (mounted) setError(desktopError(failure)) },
    )
    return () => { mounted = false }
  }, [read])

  async function refresh() {
    if (active.current) return
    active.current = true
    setBusy(true)
    setError(undefined)
    try {
      const result = await read()
      if (result.reviews.some(review => review.review_id === pending.current?.review_id)) {
        pending.current = null
        setNote("")
        setSaved(true)
      } else if (pending.current?.previous_review_id !== (result.reviews[0]?.review_id ?? null)) {
        pending.current = null
      }
      setHistory(result)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      active.current = false
      setBusy(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const api = getClient()
    if (active.current || !attemptId || !disposition || !note.trim() || !history?.can_record || !api?.record_study_review) return
    active.current = true
    const request = pending.current ?? {
      review_id: crypto.randomUUID(), run_id: runId, attempt_id: attemptId,
      previous_review_id: latest?.review_id ?? null, disposition, note: note.trim(),
    }
    pending.current = request
    setBusy(true)
    setSaved(false)
    setError(undefined)
    try {
      const review = await unwrapDesktop(api.record_study_review(request))
      if (review.run_id !== runId || review.attempt_id !== attemptId || review.review_id !== request.review_id) {
        throw new Error("The review receipt does not match this request.")
      }
      pending.current = null
      setHistory({ ...history, reviews: [review, ...history.reviews.filter(item => item.review_id !== review.review_id)].slice(0, 20) })
      setNote("")
      setSaved(true)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      active.current = false
      setBusy(false)
    }
  }

  async function close() {
    const api = getClient()
    if (active.current || !latest || closingReviewId || !history?.can_record || !api?.close_study_run) return
    active.current = true
    setBusy(true)
    setError(undefined)
    try {
      const report = await unwrapDesktop(api.close_study_run({ run_id: runId, review_id: latest.review_id }))
      const closing = report.events.at(-1)?.command
      if (report.view.run.run_id !== runId || report.view.run.state !== "CLOSED"
        || closing?.target !== "CLOSED" || closing.attempt_id !== latest.review_id) {
        throw new Error("The closing receipt does not match this review.")
      }
      onClosed(report)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      active.current = false
      setBusy(false)
    }
  }

  return <section className="study-review-panel" aria-label="Human review">
    <div className="section-heading">
      <h4>Human review</h4>
      {(latest || error) && <button type="button" className="text-button" disabled={busy} onClick={() => void refresh()}>Refresh reviews</button>}
    </div>
    {latest && <ReviewDetails review={latest} closedWith={latest.review_id === closingReviewId} />}
    {latest && history?.can_record && !closingReviewId && getClient()?.close_study_run &&
      <button type="button" className="secondary-button" disabled={busy} onClick={() => void close()}>
        Authenticate and close run
      </button>}
    {history && history.reviews.length > 1 && <details>
      <summary>Earlier reviews ({history.reviews.length - 1})</summary>
      {history.reviews.slice(1).map(review => <ReviewDetails key={review.review_id} review={review}
        closedWith={review.review_id === closingReviewId} />)}
    </details>}
    {error && <p className="notice is-error" role="alert">{error}</p>}
    {saved && <p role="status">Review saved.</p>}
    {attemptId && history && (history.can_record
      ? <form onSubmit={event => void submit(event)}>
        <label>Disposition
          <select value={disposition} disabled={busy} onChange={event => {
            pending.current = null
            setDisposition(event.target.value as ReviewDisposition | "")
          }}>
            <option value="" disabled>Choose a disposition</option>
            {Object.entries(labels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label>Review note
          <textarea rows={3} value={note} required maxLength={1000} disabled={busy} onChange={event => {
            pending.current = null
            setNote(event.target.value)
          }} />
        </label>
        <button type="submit" className="secondary-button" disabled={busy || !disposition || !note.trim()}>
          {busy ? "Checking review…" : "Authenticate and save review"}
        </button>
      </form>
      : <p>Recording a review requires device authentication in a supported HARNS desktop session.</p>)}
  </section>
}
