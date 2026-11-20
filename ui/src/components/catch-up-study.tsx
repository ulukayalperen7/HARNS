import type { FormEvent } from "react"
import { ArrowRight, FileText } from "lucide-react"
import { catchUpBounds, catchUpSourceLimit, selectCatchUpSources, type CatchUpDraft } from "@/lib/catch-up-study"
import type { Snapshot } from "@/lib/desktop"

export function CatchUpStudy({ snapshots, draft, disabled, pending, error, onChange, onSubmit, onOpenSources }: {
  snapshots: Snapshot[]
  draft: CatchUpDraft
  disabled: boolean
  pending: boolean
  error: string
  onChange: (draft: CatchUpDraft) => void
  onSubmit: (event: FormEvent) => void
  onOpenSources: () => void
}) {
  const { sources, start, split, as_of, lag_threshold, reference, descriptive } = draft
  const accepted = snapshots.filter(source => !source.rejected)
  const choices = accepted.filter(source => !sources.some(pinned => pinned.snapshot_id === source.snapshot_id || pinned.symbol === source.symbol))
  const bounds = catchUpBounds(sources)
  return <section className="surface" aria-labelledby="catch-up-title">
    <div className="section-heading"><div><h2 id="catch-up-title">Sector catch-up study</h2><p>20-session close returns · 5, 10 and 20-session forward outcomes</p></div><FileText size={22} aria-hidden="true" /></div>
    <form onSubmit={onSubmit}><fieldset disabled={disabled}>
      <label className="field"><span>Add a retained price snapshot</span><select value="" disabled={sources.length >= catchUpSourceLimit || !choices.length} onChange={event => {
        const source = choices.find(item => item.snapshot_id === event.target.value)
        if (source) onChange(selectCatchUpSources(draft, [...sources, source]))
      }}><option value="">Select a snapshot</option>{choices.map(source => <option key={source.snapshot_id} value={source.snapshot_id}>{source.symbol} · {source.start} – {source.end_exclusive} exclusive · {source.snapshot_id.slice(0, 8)}</option>)}</select><small>Choose 2 to {catchUpSourceLimit} distinct instruments. Each entry pins one accepted snapshot.</small></label>
      {new Set([...accepted, ...sources].map(source => source.symbol)).size < 2 && <p className="field-hint">This study needs sources for at least two instruments. <button className="text-button" type="button" onClick={onOpenSources}>Open Sources</button></p>}
      {sources.length > 0 && <ul className="catch-up-sources" aria-label="Pinned catch-up sources">{sources.map(source => <li key={source.snapshot_id}>
        <div><strong>{source.symbol}</strong><small className="field-hint">{source.start} – {source.end_exclusive} exclusive{source.provider ? ` · ${source.provider}` : ""}</small><code className="source-id">{source.snapshot_id}</code></div>
        <button type="button" className="text-button" aria-label={`Remove ${source.symbol} snapshot`} onClick={() => onChange(selectCatchUpSources(draft, sources.filter(item => item.snapshot_id !== source.snapshot_id)))}>Remove</button>
      </li>)}</ul>}
      {sources.length > 1 && (bounds ? <p className="field-hint">Common retained interval runs from {bounds.start} through {bounds.as_of} inclusive.</p> : <p className="inline-error" role="status">These sources have no common retained dates.</p>)}

      <div className="form-grid catch-up-dates">
        <label className="field"><span>Study start</span><input required type="date" min={bounds?.start} max={bounds?.as_of} value={start} onChange={event => onChange({ ...draft, start: event.target.value })} /></label>
        <label className="field"><span>Analysis cutoff</span><input required type="date" min={bounds?.start} max={bounds?.as_of} value={as_of} onChange={event => onChange({ ...draft, as_of: event.target.value })} /></label>
        <label className="field"><span>Out-of-sample start (optional)</span><input type="date" min={start || bounds?.start} max={as_of || bounds?.as_of} value={split} onChange={event => onChange({ ...draft, split: event.target.value })} /><small>Splits the evaluation and censors in-sample outcomes at the boundary.</small></label>
        <label className="field"><span>Lag threshold (return fraction)</span><input required inputMode="decimal" maxLength={30} value={lag_threshold} onChange={event => onChange({ ...draft, lag_threshold: event.target.value })} /><small>0.05 selects lags of at least 5 percentage points.</small></label>
      </div>
      <div className="form-grid"><label className="field"><span>Reference median</span><select value={reference} onChange={event => onChange({ ...draft, reference: event.target.value === "other_peers" ? "other_peers" : "selected_group" })}><option value="selected_group">Selected group, including target</option><option value="other_peers">Other peers, excluding target</option></select></label></div>

      <dl className="detail-grid"><div><dt>Historical event selection</dt><dd>20-session lag at or beyond the threshold and reference return strictly above zero. Events for each instrument are suppressed for the next 20 sessions.</dd></div><div><dt>Forward outcomes</dt><dd>Positive relative return means the target outperformed the reference over 5, 10 or 20 sessions. Full gap closure means the cumulative gap from the original lookback start reaches zero or higher at the forward endpoint.</dd></div></dl>
      <p className="field-hint">Rates use completed selected events. Nonclosure alone cannot establish a population false-positive rate. Candidate status and temporary versus structural lag require comparable fundamental and macro evidence.</p>
      <label className="consent-field"><input type="checkbox" checked={descriptive} onChange={event => onChange({ ...draft, descriptive: event.target.checked })} /><span>Allow descriptive analysis<small>Strict mode requires historically eligible sources. Descriptive mode uses the retained vintage and preserves quality gates and source limitations.</small></span></label>
      {error && <p className="inline-error" role="alert">{error}</p>}
      <div className="form-actions"><button className="action-button" type="submit" disabled={sources.length < 2 || !bounds}>{pending ? "Running…" : "Run catch-up study"}<ArrowRight size={16} aria-hidden="true" /></button></div>
    </fieldset></form>
  </section>
}
