import type { RefObject } from "react"
import { ArrowLeft, FileText, MessageSquare } from "lucide-react"
import { RetainedMeasurements } from "@/components/retained-measurements"
import { RetainedStudyEvidence } from "@/components/retained-study-evidence"
import { StudyFollowupLink } from "@/components/study-followup-link"
import type { ResearchReport, Snapshot, StudyFollowupOrigin } from "@/lib/desktop"
import { inclusiveSnapshotEnd } from "@/lib/desktop"
import { formatMeasurement, readableStatus, record, reportAssessment, reportConclusion, reportSources, reportTitle, strings, text } from "@/lib/report-presentation"
import { studyEvidencePolicy } from "@/lib/study-evidence"

export function ResearchReportView({ report, snapshots, reference, onBack, onDiscuss, onClosed, onFollowup, followupDisabled }: {
  report: ResearchReport
  snapshots: Snapshot[]
  reference: RefObject<HTMLElement | null>
  onBack: () => void
  onDiscuss: () => void
  onClosed: (result: ResearchReport) => void
  onFollowup: (origin: StudyFollowupOrigin) => void
  followupDisabled: boolean
}) {
  const { view } = report
  const result = view.result
  const request = record(view.request)
  const source = record(view.source_run)
  const runId = view.run.run_id
  const financialRunId = text(source?.run_id)
  const reportDigest = text(record(source?.report)?.digest)
  const policy = text(record(view.run.policy)?.name)
  const kind = text(request?.kind) ?? ({
    weekday_analysis: "weekday", technical_analysis: "technical-events", fx_stock_analysis: "fx-stock",
    disclosure_reaction_analysis: "disclosure-reaction", catchup_analysis: "catch-up",
  } as Record<string, string>)[policy ?? ""] ?? null
  const title = reportTitle(kind)
  const assessment = text(view.run.assessment) ?? text(result?.assessment)
  const warnings = [...new Set([...strings(result?.blocked_reasons), ...strings(result?.warnings)])]
  const historicalEligibility = view.point_in_time_eligible === true
  const parameters = record(result?.parameters) ?? record(request?.parameters)
  const start = text(parameters?.start)
  const end = text(parameters?.as_of) ?? text(request?.as_of)
  const data = reportSources(view, snapshots)
  const dataMode = text(result?.mode)
  const measures = record(result?.measurements)
  const supportsMeasurements = kind === "weekday" || kind === "technical-events"
  const evidencePolicy = studyEvidencePolicy(view)
  const transcript = record(view.transcript)
  const closingReview = report.events.find(event => event.command.target === "CLOSED")?.command.attempt_id
  return <article className="inspector product-report" ref={reference} tabIndex={-1} aria-labelledby="inspector-title">
    <div className="report-actions">
      <button type="button" className="text-button" onClick={onBack}><ArrowLeft size={16} aria-hidden="true" /> All reports</button>
      <button type="button" className="secondary-button" onClick={onDiscuss}><MessageSquare size={15} aria-hidden="true" /> Discuss report</button>
    </div>
    <header className="surface report-summary">
      <div className="report-symbol"><FileText size={21} aria-hidden="true" /></div>
      <div>
        <h1 id="inspector-title">{title}</h1>
        <p>{[text(result?.symbol) ?? (data.records.length === 1 ? data.records[0].symbol : null), start && end ? `${start} — ${end}` : end].filter(Boolean).join(" · ")}</p>
      </div>
      <div className="report-assessment"><span>Financial assessment</span><strong>{reportAssessment(assessment)}</strong></div>
      <section className="report-conclusion" aria-labelledby="conclusion-title">
        <h2 id="conclusion-title">Conclusion</h2>
        <p>{reportConclusion(view)}</p>
        {view.run.state === "HUMAN_REVIEW_PENDING" && <p className="field-hint">Formal review is pending. The saved analysis is available to read.</p>}
        {view.run.state === "CLOSED" && closingReview && <p className="field-hint">The run was closed through its recorded review.</p>}
      </section>
    </header>
    {supportsMeasurements && <RetainedMeasurements key={`${runId}:${view.run.state}:${reportDigest}`} runId={runId} reportDigest={reportDigest} />}
    {kind === "fx-stock" && measures && <section className="surface report-section">
      <h2>Stock and FX measurements</h2>
      <dl className="report-kpis">
        <div><dt>Usable daily pairs</dt><dd>{formatMeasurement(measures.pair_count)}</dd></div>
        <div><dt>Pearson correlation</dt><dd title={String(measures.correlation ?? "Unavailable")}>{formatMeasurement(measures.correlation)}</dd></div>
      </dl>
      <p>Correlation describes the historical return pairs. It cannot establish causation.</p>
    </section>}
    <div className="report-context-grid">
      <section className="surface report-section">
        <h2>Data sources</h2>
        {data.records.length ? <ul className="report-sources">{data.records.map(snapshot => <li key={snapshot.snapshot_id}>
          <strong>{snapshot.symbol}</strong><span>{snapshot.provider ?? "Provider unspecified"} · {snapshot.start} — {inclusiveSnapshotEnd(snapshot)}</span>
        </li>)}</ul> : <p>Price source metadata is unavailable in this view.</p>}
        {data.missing > 0 && <p>{data.missing} linked price {data.missing === 1 ? "source is" : "sources are"} outside the loaded source list.</p>}
        <dl className="detail-grid"><div><dt>Study mode</dt><dd>{dataMode ? (dataMode === "strict" ? "Strict" : dataMode.startsWith("descriptive") ? "Descriptive" : "See retained report") : "Unavailable"}</dd></div>
          <div><dt>Historical source eligibility</dt><dd>{historicalEligibility ? "Confirmed" : "Unverified"}</dd></div></dl>
      </section>
      <section className="surface report-section">
        <h2>Material limitations</h2>
        {!historicalEligibility && <p>The retained sources do not establish what was available at the historical cutoff.</p>}
        {warnings.length > 0 ? <ul>{warnings.map(warning => <li key={warning}>{readableStatus(warning)}</li>)}</ul>
          : historicalEligibility && <p>No additional limitations were reported for this run.</p>}
      </section>
    </div>
    <details className="surface report-section report-disclosure">
      <summary>Full verified financial report</summary>
      <p>Open the retained report for the complete tables, method, source links, and inputs.</p>
      <iframe title="Verified retained research report" sandbox="" srcDoc={report.report_html} loading="lazy" />
    </details>
    {evidencePolicy && financialRunId && reportDigest && <RetainedStudyEvidence
      key={`${runId}:${financialRunId}:${reportDigest}`}
      runId={runId} policyId={evidencePolicy.evidencePolicyId} financialRunId={financialRunId}
      reportDigest={reportDigest} closingReviewId={closingReview} onClosed={onClosed}
    />}
    {evidencePolicy?.followup && view.run.state === "CLOSED" && <StudyFollowupLink key={runId} report={report} disabled={followupDisabled} onFollowup={onFollowup} />}
    <details className="surface report-section report-disclosure">
      <summary>Advanced details</summary>
      <dl className="detail-grid">
        <div><dt>Report run</dt><dd className="source-id">{runId}</dd></div>
        <div><dt>Source run</dt><dd className="source-id">{financialRunId ?? "Unavailable"}</dd></div>
        <div><dt>Report SHA-256</dt><dd className="source-id">{reportDigest ?? "Unavailable"}</dd></div>
        <div><dt>Lifecycle state</dt><dd>{view.run.state}</dd></div>
        <div><dt>Analytical state</dt><dd>{view.analytical_state ?? text(result?.analytical_state) ?? "Unavailable"}</dd></div>
        <div><dt>Verification scope</dt><dd>{text(view.verification_scope) ?? "Unavailable"}</dd></div>
      </dl>
      <h3>Lifecycle events</h3>
      {report.events.length ? <ol className="report-events">{report.events.map((event, index) => <li key={index}>
        <strong>{readableStatus(event.command.target)}</strong> <time dateTime={event.command.at}>{event.command.at}</time>
        <small>{event.command.skip_reason ?? `${event.before.state} → ${event.after.state}`}</small>
      </li>)}</ol> : <p>No lifecycle events were retained.</p>}
      {transcript && <details><summary>Tool receipts and transcript</summary><pre>{JSON.stringify(transcript, null, 2)}</pre></details>}
      {result?.quality_diagnostics && <details><summary>Raw quality diagnostics</summary><pre>{JSON.stringify(result.quality_diagnostics, null, 2)}</pre></details>}
    </details>
  </article>
}
