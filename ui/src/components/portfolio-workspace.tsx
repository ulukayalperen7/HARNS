import { useApplication } from "@/lib/application-client"
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react"
import { BriefcaseBusiness, Plus, Trash2 } from "lucide-react"
import { HoldingValuationForm } from "@/components/holding-valuation"
import { desktopError, unwrapDesktop, type Asset, type ResearchHolding } from "@/lib/desktop"
import "./portfolio-workspace.css"

export function PortfolioWorkspace({ active }: { active: boolean }) {
  const { getClient, onReady } = useApplication()
  const [adding, setAdding] = useState(false)
  const [holdings, setHoldings] = useState<ResearchHolding[]>([])
  const [assets, setAssets] = useState<Asset[]>([])
  const [ready, setReady] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [symbol, setSymbol] = useState("")
  const [quantity, setQuantity] = useState("")
  const [date, setDate] = useState("")
  const [cost, setCost] = useState("")
  const [valuationId, setValuationId] = useState("")
  const request = useRef<{ key: string; payload: ResearchHolding } | null>(null)
  const valuationHolding = holdings.find(holding => holding.holding_id === valuationId)

  const refresh = useCallback(async () => {
    const api = getClient()
    if (!api?.get_research_portfolio) throw new Error("Open the desktop app to use this local portfolio.")
    const [portfolio, catalog] = await Promise.all([
      unwrapDesktop(api.get_research_portfolio()), unwrapDesktop(api.get_asset_catalog()),
    ])
    setHoldings(portfolio.holdings)
    setAssets(catalog.assets)
    setReady(true)
  }, [getClient])
  useEffect(() => {
    if (!active) return
    let live = true
    const load = () => { setError(""); void refresh().catch(failure => { if (live) setError(desktopError(failure)) }) }
    load()
    const stop = onReady(load)
    return () => { live = false; stop() }
  }, [active, onReady, refresh])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const api = getClient()
    if (!api || busy) return
    const fields = { symbol, quantity: quantity.trim(), acquired_on: date, unit_cost_try: cost.trim() || null }
    const key = JSON.stringify(fields)
    if (request.current?.key !== key) request.current = { key, payload: { holding_id: crypto.randomUUID(), ...fields } }
    const payload = request.current.payload
    setBusy(true); setError(""); setNotice("")
    try {
      const saved = await unwrapDesktop(api.add_research_holding(payload))
      if (Object.entries(payload).some(([field, value]) => saved[field as keyof ResearchHolding] !== value)) throw new Error("The saved holding could not be confirmed. Retry this entry.")
      setHoldings(current => [...current.filter(item => item.holding_id !== saved.holding_id), saved])
      setQuantity(""); setCost(""); request.current = null
      setAdding(false)
      setNotice("Holding saved.")
      await refresh()
    } catch (failure) { setError(desktopError(failure)) }
    finally { setBusy(false) }
  }
  async function remove(holding: ResearchHolding) {
    const api = getClient()
    if (!api || busy) return
    setBusy(true); setError(""); setNotice("")
    try {
      const result = await unwrapDesktop(api.remove_research_holding({ holding_id: holding.holding_id }))
      if (result.holding_id !== holding.holding_id) throw new Error("The removal could not be confirmed.")
      setHoldings(current => current.filter(item => item.holding_id !== holding.holding_id))
      if (valuationId === holding.holding_id) setValuationId("")
      setNotice("Holding removed.")
      await refresh()
    } catch (failure) { setError(desktopError(failure)) }
    finally { setBusy(false) }
  }
  return <section className="workspace-page portfolio-workspace" aria-labelledby="portfolio-title">
    <header className="workspace-heading"><div><h1 id="portfolio-title">Holdings</h1><p>Record shares and value them against saved prices.</p></div>
      {ready && holdings.length > 0 && !adding && <button type="button" className="action-button" onClick={() => setAdding(true)}><Plus size={15} />Add holding</button>}</header>
    {notice && <p role="status">{notice}</p>}
    {error && <div role="alert" className="market-error">{error} <button type="button" className="text-button" disabled={busy} onClick={() => { setError(""); void refresh().catch(failure => setError(desktopError(failure))) }}>Reload holdings</button></div>}
    {ready && <>
      {adding && <form onSubmit={save} className="portfolio-form">
        <label className="field">Instrument<select aria-label="Instrument" required disabled={busy} value={symbol} onChange={event => setSymbol(event.target.value)}><option value="">Select instrument</option>{assets.filter(asset => asset.listing_status === "listed").map(asset => <option key={asset.symbol} value={asset.symbol}>{asset.symbol}</option>)}</select></label>
        <label className="field">Quantity (shares)<input required pattern="[0-9]{1,18}([.][0-9]{1,12})?" inputMode="decimal" disabled={busy} maxLength={31} value={quantity} onChange={event => setQuantity(event.target.value)} placeholder="e.g. 10.5" /></label>
        <label className="field">Acquired on<input required type="date" disabled={busy} value={date} onChange={event => setDate(event.target.value)} /></label>
        <label className="field">Unit cost (TRY, optional)<input pattern="[0-9]{1,18}([.][0-9]{1,12})?" inputMode="decimal" disabled={busy} maxLength={31} value={cost} onChange={event => setCost(event.target.value)} placeholder="Not supplied" /></label>
        <div className="form-actions"><button type="button" className="secondary-button" disabled={busy} onClick={() => setAdding(false)}>Cancel</button><button type="submit" className="action-button" disabled={busy}>Save holding</button></div>
      </form>}
      {!holdings.length ? !adding && <div className="portfolio-empty"><BriefcaseBusiness size={26} aria-hidden="true" /><h2>Add your first holding</h2><p>Choose an instrument, enter the shares you own and the date you acquired them.</p><button className="action-button" onClick={() => setAdding(true)}><Plus size={15} />Add holding</button></div> : <div className="portfolio-table">
        <table>
          <caption className="screen-reader-only">Manual research holdings</caption>
          <thead><tr><th>Instrument</th><th>Acquired on</th><th>Quantity</th><th>Unit cost · TRY</th><th><span className="screen-reader-only">Actions</span></th></tr></thead>
          <tbody>{holdings.map(holding => <tr key={holding.holding_id}>
            <td><strong>{holding.symbol}</strong></td><td>{holding.acquired_on}</td><td>{holding.quantity}</td>
            <td>{holding.unit_cost_try ?? "Not supplied"}</td>
            <td className="portfolio-actions">
              {getClient()?.value_research_holding && <button type="button" className="text-button" disabled={busy}
                aria-pressed={valuationId === holding.holding_id} onClick={() => setValuationId(holding.holding_id)}>Value holding</button>}
              <button type="button" className="text-button" disabled={busy}
                aria-label={`Remove ${holding.symbol} holding acquired ${holding.acquired_on}`}
                onClick={() => void remove(holding)}><Trash2 size={15} aria-hidden="true" />Remove</button>
            </td>
          </tr>)}</tbody>
        </table>
      </div>}
      {valuationHolding && <HoldingValuationForm key={valuationHolding.holding_id}
        holding={valuationHolding} onClose={() => setValuationId("")} />}
    </>}
    {!ready && !error && <p role="status">Loading local portfolio…</p>}
  </section>
}
