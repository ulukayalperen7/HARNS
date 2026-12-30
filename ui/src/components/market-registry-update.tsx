import { useState, type FormEvent } from "react"
import { useApplication } from "@/lib/application-client"
import { desktopError, unwrapDesktop } from "@/lib/desktop"

export function MarketRegistryUpdate({ lastSync, onUpdated }: {
  lastSync?: string | null
  onUpdated: () => void
}) {
  const { getClient } = useApplication()
  const [source, setSource] = useState("")
  const [sourceDate, setSourceDate] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [authorized, setAuthorized] = useState(false)
  const [working, setWorking] = useState(false)
  const [result, setResult] = useState<{ text: string; error: boolean } | null>(null)

  async function synchronize(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const api = getClient()
    if (!api?.sync_market_registry || !authorized || working || !file) return
    if (!file.size || file.size > 512 * 1024) {
      setResult({ text: "Choose a listing CSV up to 512 KiB.", error: true })
      return
    }
    setWorking(true)
    setResult(null)
    try {
      const bytes = new Uint8Array(await file.arrayBuffer())
      let binary = ""
      for (const byte of bytes) binary += String.fromCharCode(byte)
      const reply = await unwrapDesktop(api.sync_market_registry({
        source: source.trim(), source_date: sourceDate, csv: btoa(binary), authorized,
      }))
      setResult({ text: reply.changed ? `${reply.changed} listing updates applied.` : "The registry already has this update.", error: false })
      onUpdated()
    } catch (failure) {
      setResult({ text: desktopError(failure), error: true })
    } finally {
      setWorking(false)
    }
  }

  return <details className="market-acquire">
    <summary>Update verified listings</summary>
    <p className="market-muted">{lastSync
      ? `Last verified update imported ${new Date(lastSync).toLocaleDateString()}.`
      : "No exchange update has been imported into this workspace."}</p>
    <form onSubmit={event => void synchronize(event)}>
      <fieldset disabled={working}>
        <label className="field"><span>Exchange or licensed publication</span>
          <input required maxLength={240} value={source} onChange={event => setSource(event.target.value)} />
        </label>
        <label className="field"><span>Publication date</span>
          <input required type="date" value={sourceDate} onChange={event => setSourceDate(event.target.value)} />
        </label>
        <label className="field"><span>Listing update file</span>
          <input required type="file" accept=".csv,text/csv" onChange={event => setFile(event.target.files?.[0] ?? null)} />
          <small>ISIN, FIGI, Ticker, Name, Status, EffectiveDate, PreviousTicker</small>
        </label>
        <label className="market-authorization"><input type="checkbox" required checked={authorized} onChange={event => setAuthorized(event.target.checked)} />
          I verified the listing update against its source and have permission to retain it.
        </label>
        <button type="submit" className="secondary-button" disabled={!authorized}>{working ? "Updating…" : "Update listings"}</button>
      </fieldset>
    </form>
    {result && <p role={result.error ? "alert" : "status"}>{result.text}</p>}
  </details>
}
