import { ArrowDownToLine, ArrowRight, Database, FileText, FlaskConical, ShieldCheck } from "lucide-react"
import type { Workspace, WorkspacePage } from "@/lib/desktop"
import { reportAssessment, reportDate, reportTitle } from "@/lib/report-presentation"

export function WorkspaceOverview({ workspace, connected, pending, onNavigate, onOpenRun, onRefresh }: {
  workspace: Workspace | null
  connected: boolean
  pending: boolean
  onNavigate: (page: WorkspacePage) => void
  onOpenRun: (runId: string) => void
  onRefresh: () => void
}) {
  const sources = workspace?.snapshots.filter(snapshot => !snapshot.rejected) ?? []
  const reports = [...(workspace?.runs ?? [])].sort((left, right) => right.created_at.localeCompare(left.created_at))
  const pendingReviews = reports.filter(run => run.state === "HUMAN_REVIEW_PENDING").length
  return <div className="product-overview">
    <section className="overview-intro" aria-labelledby="overview-title">
      <div>
        <h1 id="overview-title">Research workspace</h1>
        <p>Analyze retained financial data and revisit the evidence behind each result.</p>
        <div className="overview-actions">
          <button type="button" className="action-button" onClick={() => onNavigate("study")}>
            <FlaskConical size={17} aria-hidden="true" /> New analysis <ArrowRight size={16} aria-hidden="true" />
          </button>
          <button type="button" className="secondary-button" onClick={() => onNavigate("sources")}>
            <ArrowDownToLine size={17} aria-hidden="true" /> Get price data
          </button>
        </div>
      </div>
      {workspace && <div className="overview-status"><span /> Local workspace</div>}
    </section>
    {!workspace && <section className="surface overview-unavailable" aria-label="Workspace status">
      {pending ? <p role="status">Opening local workspace…</p> : connected ? <>
        <p>Workspace records are unavailable.</p>
        <button type="button" className="secondary-button" onClick={onRefresh}>Retry</button>
      </> : <p>Open the HARNS desktop app to access your saved data and reports.</p>}
    </section>}
    {workspace && <>
      <div className="overview-metrics">
        <OverviewMetric icon={<Database size={18} aria-hidden="true" />} label="Usable price sources" value={sources.length} onClick={() => onNavigate("sources")} />
        <OverviewMetric icon={<FileText size={18} aria-hidden="true" />} label="Saved reports" value={reports.length} onClick={() => onNavigate("history")} />
        <OverviewMetric icon={<ShieldCheck size={18} aria-hidden="true" />} label="Awaiting review" value={pendingReviews} onClick={() => onNavigate("history")} />
      </div>
      <div className="overview-columns">
        <section className="surface overview-list" aria-labelledby="recent-reports">
          <div className="section-heading"><h2 id="recent-reports">Recent reports</h2>
            {!!reports.length && <button className="text-button" onClick={() => onNavigate("history")}>All reports <ArrowRight size={15} aria-hidden="true" /></button>}
          </div>
          {reports.length ? <ul>{reports.slice(0, 4).map(run => <li key={run.run_id}>
            <button onClick={() => onOpenRun(run.run_id)}>
              <FileText size={17} aria-hidden="true" />
              <span><strong>{reportTitle(run.kind)}</strong><small>{reportDate(run.created_at)} · {reportAssessment(run.assessment)}</small></span>
              <ArrowRight size={16} aria-hidden="true" />
            </button>
          </li>)}</ul> : <div className="overview-empty"><FileText size={23} aria-hidden="true" /><p>Reports appear here after you run an analysis.</p></div>}
        </section>
        <section className="surface overview-list" aria-labelledby="saved-prices">
          <div className="section-heading"><h2 id="saved-prices">Saved prices</h2>
            {!!sources.length && <button className="text-button" onClick={() => onNavigate("sources")}>View sources <ArrowRight size={15} aria-hidden="true" /></button>}
          </div>
          {sources.length ? <ul>{sources.slice(0, 4).map(snapshot => <li className="overview-data-row" key={snapshot.snapshot_id}>
            <Database size={17} aria-hidden="true" /><span><strong>{snapshot.symbol}</strong><small>{snapshot.row_count.toLocaleString()} retained observations</small></span>
          </li>)}</ul> : <div className="overview-empty"><Database size={23} aria-hidden="true" /><p>Save price history for an instrument to start a study.</p></div>}
        </section>
      </div>
      {(workspace.snapshots.length >= 100 || reports.length >= 100) && <p className="field-hint">Counts reflect the records loaded in this workspace view.</p>}
    </>}
  </div>
}

function OverviewMetric({ icon, label, value, onClick }: { icon: React.ReactNode; label: string; value: number; onClick: () => void }) {
  return <button className="overview-metric" type="button" onClick={onClick}>
    <span className="overview-metric-icon">{icon}</span>
    <span className="overview-metric-text"><span>{label}</span><strong>{value.toLocaleString()}</strong></span>
    <ArrowRight size={16} aria-hidden="true" />
  </button>
}
