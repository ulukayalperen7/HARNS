import { useApplication } from "@/lib/application-client"
import { useEffect, useState, type FormEvent } from "react"
import { desktopError, unwrapDesktop, type HoldingValuation, type ResearchHolding, type Snapshot } from "@/lib/desktop"

function lastIncludedDate(endExclusive: string) {
  const end = new Date(`${endExclusive}T00:00:00Z`)
  end.setUTCDate(end.getUTCDate() - 1)
  return end.toISOString().slice(0, 10)
}

export function HoldingValuationForm({ holding, onClose }: {
  holding: ResearchHolding
  onClose: () => void
}) {
  const { getClient } = useApplication()
  const [sources, setSources] = useState<Snapshot[] | null>(null)
  const [snapshotId, setSnapshotId] = useState("")
  const [session, setSession] = useState("")
  const [sameBasis, setSameBasis] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [valuation, setValuation] = useState<HoldingValuation | null>(null)
  useEffect(() => {
    let live = true
    const api = getClient()
    if (!api?.get_asset_sources) return
    void unwrapDesktop(api.get_asset_sources({ symbol: holding.symbol })).then(response => {
      if (live) setSources(response.snapshots.filter(source => !source.rejected
        && (!source.currency || source.currency === "TRY")
        && source.end_exclusive > holding.acquired_on))
    }).catch(failure => { if (live) setError(desktopError(failure)) })
    return () => { live = false }
  }, [holding.symbol, holding.acquired_on, getClient])

  const snapshot = sources?.find(source => source.snapshot_id === snapshotId)
  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const api = getClient()
    if (!api?.value_research_holding || !snapshot || !session || !sameBasis || busy) return
    setBusy(true)
    setValuation(null)
    setError("")
    try {
      const result = await unwrapDesktop(api.value_research_holding({
        holding_id: holding.holding_id, snapshot_id: snapshot.snapshot_id, session, assume_share_basis: true,
      }))
      if (result.holding_id !== holding.holding_id || result.snapshot_id !== snapshot.snapshot_id
        || result.session !== session || result.quantity !== holding.quantity) {
        throw new Error("The valuation response does not match the selected holding and price source.")
      }
      setValuation(result)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <section className="holding-valuation" aria-label="Holding valuation">
    <header>
      <h2>Value {holding.symbol} holding</h2>
      <button className="text-button" type="button" onClick={onClose}>Close</button>
    </header>
    {sources === null && !error && <p role="status">Loading retained price sources…</p>}
    {sources?.length === 0 && <p>No compatible retained prices cover this holding's acquisition date or later.</p>}
    {!!sources?.length && <form className="holding-valuation-form" onSubmit={calculate}>
      <label className="field">Price snapshot
        <select required value={snapshotId} disabled={busy} onChange={event => {
          setSnapshotId(event.target.value); setSession(""); setValuation(null); setSameBasis(false)
        }}>
          <option value="">Select retained prices</option>
          {sources.map(source => <option key={source.snapshot_id} value={source.snapshot_id}>
            {source.start} to {lastIncludedDate(source.end_exclusive)} · {source.snapshot_id.slice(0, 8)}
          </option>)}
        </select>
      </label>
      <label className="field">Trading session
        <input type="date" required value={session} disabled={!snapshot || busy}
          min={snapshot && (snapshot.start > holding.acquired_on ? snapshot.start : holding.acquired_on)}
          max={snapshot && lastIncludedDate(snapshot.end_exclusive)}
          onChange={event => { setSession(event.target.value); setValuation(null) }} />
      </label>
      <label className="holding-valuation-basis">
        <input type="checkbox" checked={sameBasis} disabled={!snapshot || busy}
          onChange={event => { setSameBasis(event.target.checked); setValuation(null) }} />
        This quantity is on the price source's adjusted share basis.
      </label>
      <button type="submit" className="secondary-button" disabled={!snapshot || !session || !sameBasis || busy}>
        {busy ? "Reading closing price…" : "Calculate value"}
      </button>
    </form>}
    {error && <p className="market-error" role="alert">{error}</p>}
    {valuation && <p role="status"><strong>{valuation.value_try} TRY</strong> · {valuation.quantity} shares × {valuation.close_try} TRY
      at the retained {valuation.session} close. Descriptive valuation.</p>}
  </section>
}
