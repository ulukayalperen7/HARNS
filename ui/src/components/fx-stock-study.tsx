import { ArrowRight, ChartNoAxesCombined, RefreshCw } from "lucide-react"
import type { FormEvent } from "react"
import { ContextField } from "@/components/context-field"
import type { ResearchContextCatalog, Snapshot } from "@/lib/desktop"
import { contextCount, fxStockMacroMode, fxStockPriceMatches, matchingFxStockAttachments, type FxStockDraft } from "@/lib/fx-stock-study"

type Props = {
  snapshots: Snapshot[]
  catalog: ResearchContextCatalog
  draft: FxStockDraft
  disabled: boolean
  pending: boolean
  loading: boolean
  catalogError: string
  error: string
  onChange: (draft: FxStockDraft) => void
  onRefresh: () => void
  onSubmit: (event: FormEvent) => void
  onOpenSources: () => void
}

export function FxStockStudy({ snapshots, catalog, draft, disabled, pending, loading, catalogError, error, onChange, onRefresh, onSubmit, onOpenSources }: Props) {
  const eligible = snapshots.filter(fxStockPriceMatches)
  const price = eligible.find(item => item.snapshot_id === draft.snapshotId)
  const macros = catalog.macro_contexts.filter(item => item.mode === fxStockMacroMode(draft.descriptive))
  const macro = macros.find(item => item.reference.key === draft.macroKey)
  const { bundles, selections } = matchingFxStockAttachments(catalog, macro)
  const bundle = bundles.find(item => item.reference.key === draft.bundleKey)
  const selection = selections.find(item => item.reference.key === draft.contextKey)
  const minStart = [price?.start, macro?.start].filter(Boolean).sort().at(-1)

  return <section className="surface">
    <div className="section-heading"><div><h2>FX and stock study</h2><p>Compare paired stock and currency returns across adjacent completed sessions.</p></div><ChartNoAxesCombined size={22} aria-hidden="true" /></div>
    <form onSubmit={onSubmit}><fieldset disabled={disabled}>
      <ContextField name="Equity price snapshot" hint="Retained prices in TRY per share."><select required value={draft.snapshotId} onChange={event => onChange({ ...draft, snapshotId: event.target.value })}>
        <option value="">Select a retained equity</option>
        {eligible.map(item => <option key={item.snapshot_id} value={item.snapshot_id}>{item.symbol} · {item.start} to {item.end_exclusive} exclusive · {item.snapshot_id.slice(0, 8)}</option>)}
      </select></ContextField>
      {!eligible.length && <p className="field-hint">No retained TRY equity is available. <button type="button" className="text-button" onClick={onOpenSources}>Open Sources</button></p>}
      <label className="consent-field"><input type="checkbox" checked={draft.descriptive} onChange={event => onChange({ ...draft, descriptive: event.target.checked, macroKey: "", bundleKey: "", contextKey: "" })} /><span>Allow descriptive analysis<small>Use retained vintages with assumed timing and visible data limitations.</small></span></label>

      <fieldset className="research-context-group"><legend>Retained context</legend>
        <ContextField name="FX context report" hint="The verified report supplies the exact study cutoff and fixing assumptions."><select required value={draft.macroKey} onChange={event => onChange({ ...draft, macroKey: event.target.value, bundleKey: "", contextKey: "" })}>
          <option value="">Select an FX context report</option>
          {macros.map(item => <option key={item.reference.key} value={item.reference.key}>{item.label} · {item.as_of} · {item.reference.digest.slice(0, 8)}</option>)}
        </select></ContextField>
        {loading && <p className="field-hint" role="status">Reading retained context…</p>}
        {catalogError && <p className="inline-error" role="alert">{catalogError}</p>}
        {!loading && !catalogError && !macros.length && <p className="field-hint">No retained FX context report matches the {draft.descriptive ? "descriptive" : "strict"} mode.</p>}
        {(catalog.omitted ?? 0) > 0 && <p className="field-hint">Some saved context artifacts failed verification and are unavailable.</p>}
        {catalog.truncated && <p className="field-hint">The catalog is bounded. Register an exact artifact reference in Sources to locate a specific report.</p>}
        {macro && <dl className="detail-grid">
          <div><dt>Analysis cutoff</dt><dd><time dateTime={macro.as_of}>{macro.as_of}</time></dd></div>
          <div><dt>FX observations</dt><dd>{macro.observation_count} retained · {macro.excluded_source_count} excluded · {macro.unavailable_count} unavailable</dd></div>
          <div><dt>Assumed fixing time</dt><dd>{macro.assumed_fixing_time ? `${macro.assumed_fixing_time} Istanbul` : "Unavailable"}</dd></div>
          <div><dt>Historical eligibility</dt><dd>{macro.point_in_time_eligible ? "Verified" : "Unverified"}</dd></div>
        </dl>}
        <div className="form-grid">
          <ContextField name="Macro bundle" hint={macro ? "Optional policy, inflation and FX context at the same cutoff." : "Select the FX context report first."}><select value={draft.bundleKey} disabled={!macro || !bundles.length} onChange={event => onChange({ ...draft, bundleKey: event.target.value })}><option value="">{macro && !bundles.length ? "No matching macro bundle" : "None"}</option>{bundles.map(item => <option key={item.reference.key} value={item.reference.key}>{item.label} · {item.reference.digest.slice(0, 8)}</option>)}</select></ContextField>
          <ContextField name="Observed claims" hint={macro ? "Optional source-only news or speech at the same cutoff." : "Select the FX context report first."}><select value={draft.contextKey} disabled={!macro || !selections.length} onChange={event => onChange({ ...draft, contextKey: event.target.value })}><option value="">{macro && !selections.length ? "No matching observed selection" : "None"}</option>{selections.map(item => <option key={item.reference.key} value={item.reference.key}>{item.label} · {contextCount(item.selected_count, "claim")} · {item.reference.digest.slice(0, 8)}</option>)}</select></ContextField>
        </div>
        {bundle && <p className="field-hint">Macro bundle · {contextCount(bundle.available_count, "available component")} · {bundle.unavailable_count} unavailable</p>}
        {selection && <p className="field-hint">Observed selection · {contextCount(selection.selected_count, "claim")} · {contextCount(selection.excluded_source_count, "excluded source")} · {selection.point_in_time_eligible ? "Historically eligible" : "Historical eligibility unverified"}</p>}
        <div className="form-actions"><button type="button" className="secondary-button" disabled={loading} onClick={onRefresh}><RefreshCw size={14} aria-hidden="true" />Refresh context</button><button type="button" className="secondary-button" onClick={onOpenSources}>Manage context in Sources</button></div>
      </fieldset>

      <fieldset className="research-context-group"><legend>Pairing and session clocks</legend>
        <div className="form-grid">
          <ContextField name="Study start" hint={minStart ? `Shared retained window starts ${minStart}.` : undefined}><input required type="date" min={minStart} value={draft.start} onChange={event => onChange({ ...draft, start: event.target.value })} /></ContextField>
          <ContextField name="FX currency" hint="Official buying rate in TRY per unit of foreign currency."><select value={draft.currency} onChange={event => onChange({ ...draft, currency: event.target.value === "EUR" ? "EUR" : "USD" })}><option value="USD">USD</option><option value="EUR">EUR</option></select></ContextField>
          <ContextField name="Minimum pairs for correlation"><input required type="number" min={2} step={1} value={draft.minimumPairs} onChange={event => onChange({ ...draft, minimumPairs: event.target.value })} /></ContextField>
        </div>
        {draft.descriptive && <div className="form-grid">
          <ContextField name="Assumed full-day close" hint="Istanbul local time."><input required type="time" step={1} value={draft.fullClose} onChange={event => onChange({ ...draft, fullClose: event.target.value })} /></ContextField>
          <ContextField name="Assumed half-day close" hint="Istanbul local time."><input required type="time" step={1} value={draft.halfClose} onChange={event => onChange({ ...draft, halfClose: event.target.value })} /></ContextField>
        </div>}
        <p className="field-hint">Returns use fractional units. Missing stock prices or FX fixings exclude the affected pairs. FX fixings and stock closes occur at different times.</p>
      </fieldset>
      {error && <p className="inline-error" role="alert">{error}</p>}
      <div className="form-actions"><button className="action-button" type="submit" disabled={!price || !macro || loading}>{pending ? "Running…" : "Run FX and stock study"}<ArrowRight size={16} aria-hidden="true" /></button></div>
    </fieldset></form>
  </section>
}
