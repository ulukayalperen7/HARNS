import { useRef, useState, type FormEvent } from "react"
import { useApplication } from "@/lib/application-client"
import {
  desktopError, shiftCalendarDate, unwrapDesktop, type Asset, type AssetCatalog, type Snapshot,
} from "@/lib/desktop"

const supportedSize = 192 * 1024
const adjusted = "provider-split-adjusted-dividend-exclusive-latest-vintage"
const unadjusted = "unadjusted-traded-ohlc"

type PriceLimits = Pick<AssetCatalog, "calendar_start" | "calendar_end_exclusive" | "last_importable_date">

export function MarketPricesForm({ asset, limits, onSaved }: {
  asset: Asset
  limits: PriceLimits
  onSaved: (snapshot: Snapshot, message: string) => void
}) {
  const { getClient } = useApplication()
  const last = [shiftCalendarDate(limits.calendar_end_exclusive, -1), limits.last_importable_date].sort()[0]
  const [start, setStart] = useState([shiftCalendarDate(last, -89), limits.calendar_start].sort()[1])
  const [end, setEnd] = useState(last)
  const [method, setMethod] = useState<"file" | "network">("file")
  const [authorized, setAuthorized] = useState(false)
  const [source, setSource] = useState("")
  const [basis, setBasis] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState("")
  const attempt = useRef<{ signature: string; identity: string } | null>(null)
  const inFlight = useRef(false)

  function resetRequest() {
    attempt.current = null
    setError("")
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inFlight.current || !authorized) return
    const client = getClient()
    if (start < limits.calendar_start || start > end || end > last) {
      setError("Choose a covered range of complete trading dates.")
      return
    }
    if (method === "file" && (!file || file.size < 1 || file.size > supportedSize || !basis || !source.trim())) {
      setError("Choose a CSV up to 192 KiB, enter its source, and select its documented price basis.")
      return
    }
    const signature = JSON.stringify([method, start, end, source, basis, file?.name, file?.lastModified])
    const requestId = attempt.current?.signature === signature ? attempt.current.identity : crypto.randomUUID()
    attempt.current = { signature, identity: requestId }
    const request = { attempt_id: requestId, symbol: asset.symbol, start, end: shiftCalendarDate(end, 1), authorized }
    inFlight.current = true
    setWorking(true)
    setError("")
    try {
      if (method === "network" && client?.retrieve_market_prices) {
        const result = await unwrapDesktop(client.retrieve_market_prices(request))
        const status = result.snapshot.rejected ? "The source data could not pass validation."
          : result.reused ? "Opened recent saved prices." : "Retrieved and saved daily prices."
        onSaved(result.snapshot, status)
      } else if (method === "file" && client?.import_market_prices && file) {
        const bytes = new Uint8Array(await file.arrayBuffer())
        let binary = ""
        for (const byte of bytes) binary += String.fromCharCode(byte)
        const result = await unwrapDesktop(client.import_market_prices({ ...request, source: source.trim(), basis, csv: btoa(binary) }))
        onSaved(result.snapshot, "Imported and saved daily prices.")
      } else {
        throw new Error("Price acquisition requires the HARNS desktop app.")
      }
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setWorking(false)
      inFlight.current = false
    }
  }

  return <form className="market-acquire" onSubmit={event => void save(event)}>
    <fieldset disabled={working}>
      <div className="market-range">
        <label className="field"><span>From</span><input type="date" required min={limits.calendar_start} max={last} value={start} onChange={event => { setStart(event.target.value); resetRequest() }} /></label>
        <label className="field"><span>Through</span><input type="date" required min={start} max={last} value={end} onChange={event => { setEnd(event.target.value); resetRequest() }} /></label>
        <label className="field"><span>Price source</span><select value={method} onChange={event => {
          setMethod(event.target.value === "network" ? "network" : "file")
          setAuthorized(false)
          resetRequest()
        }}><option value="file">Import a file</option><option value="network">Retrieve from Yahoo Finance</option></select></label>
      </div>
      {method === "file" && <div className="form-grid">
        <label className="field"><span>Price file</span><input type="file" required accept=".csv,text/csv" onChange={event => { setFile(event.target.files?.[0] ?? null); resetRequest() }} />
          <small>CSV columns: Date, Open, High, Low, Close, Volume.</small></label>
        <label className="field"><span>Source name</span><input required maxLength={100} value={source} onChange={event => { setSource(event.target.value); resetRequest() }} /></label>
        <label className="field"><span>Price basis</span><select required value={basis} onChange={event => { setBasis(event.target.value); resetRequest() }}>
          <option value="">Select the source’s basis</option>
          <option value={adjusted}>Split-adjusted, excluding dividends</option>
          <option value={unadjusted}>Unadjusted trading prices</option>
        </select></label>
      </div>}
      <label className="market-authorization"><input type="checkbox" required checked={authorized} onChange={event => setAuthorized(event.target.checked)} />
        {method === "file" ? "I have permission to retain and analyze this data." : "I have permission to retrieve, retain, and analyze this provider’s data."}
      </label>
      {error && <p role="alert" className="market-error">{error}</p>}
      <button className="action-button" type="submit" disabled={!authorized}>{working ? "Saving prices…" : method === "file" ? "Import prices" : "Retrieve prices"}</button>
    </fieldset>
  </form>
}
