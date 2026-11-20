import type { ChatStudyDraft } from "@/lib/chat-studies"
import type { SelectedEvidence } from "@/lib/research-workspace"

export function ChatAnalysisSettings({ value, onChange, evidence, disabled }: { value: ChatStudyDraft; onChange: (value: ChatStudyDraft) => void; evidence: SelectedEvidence[]; disabled: boolean }) {
  const sources = evidence.filter(item => item.kind === "snapshot")
  const snapshot = sources.length === 1 ? sources[0].snapshot : null
  const source = snapshot?.rejected ? null : snapshot
  const update = (patch: Partial<ChatStudyDraft>) => onChange({ ...value, ...patch })
  return <details className="chat-analysis-settings">
    <summary>Analysis · {value.enabled ? `${value.kind === "weekday" ? "Weekday" : "Technical"} enabled for next message` : "Off"}</summary>
    <fieldset disabled={disabled}>
      <label className="consent-field"><input type="checkbox" checked={value.enabled} onChange={event => update({ enabled: event.target.checked })} /><span>Allow one study in the next message</span></label>
      <small className="chat-status">{source ? `${source.symbol} · ${source.snapshot_id.slice(0, 8)} · ${source.start} — ${source.end_exclusive} (end excluded)` : "Select one accepted snapshot to run an analysis."}</small>
      <div className="form-grid">
        <label className="field"><span>Study</span><select value={value.kind} onChange={event => update({ kind: event.target.value as ChatStudyDraft["kind"] })}><option value="weekday">Weekday pattern</option><option value="technical">Technical events</option></select></label>
        {value.kind === "weekday" ? <label className="field"><span>Cost per side · bps</span><input type="text" inputMode="decimal" value={value.per_side_cost_bps} placeholder="Explicit cost, including 0" onChange={event => update({ per_side_cost_bps: event.target.value })} /></label> : <div className="field"><span>Preset</span><small>technical-catalog:1</small></div>}
        <label className="field"><span>Start</span><input type="date" value={value.start} onChange={event => update({ start: event.target.value })} /></label>
        <label className="field"><span>Out-of-sample split</span><input type="date" value={value.split} onChange={event => update({ split: event.target.value })} /></label>
        <label className="field"><span>Research cutoff</span><input type="date" value={value.as_of} onChange={event => update({ as_of: event.target.value })} /></label>
      </div>
      <label className="consent-field"><input type="checkbox" checked={value.descriptive} onChange={event => update({ descriptive: event.target.checked })} /><span>Descriptive analysis<small>Retain source limitations; this does not establish historical eligibility.</small></span></label>
    </fieldset>
  </details>
}
