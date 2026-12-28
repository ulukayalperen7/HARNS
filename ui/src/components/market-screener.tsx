import { useApplication } from "@/lib/application-client"
import { useState, type FormEvent } from "react"
import {
  desktopError, unwrapDesktop,
  type ScreenerMetric, type ScreenerRequest, type ScreenerResult, type ScreenerRow,
} from "@/lib/desktop"

const metrics = [
  { key: "close", label: "Close (TRY)", min: 0 },
  { key: "change_pct", label: "Change (%)" },
  { key: "volume", label: "Volume (shares)", min: 0 },
] as const
const boundKeys = ["min", "max"] as const
const rowStatus = {
  no_source: "No saved snapshot covers this date.",
  source_unavailable: "Saved source unavailable or incompatible.",
  not_scheduled: "No scheduled session.",
  missing_row: "No retained row for this session.",
}
const decimalFormat = new Intl.NumberFormat("en", { maximumFractionDigits: 4 })
const changeFormat = new Intl.NumberFormat("en", {
  maximumFractionDigits: 4, signDisplay: "exceptZero",
})

function displayMetric(metric: ScreenerMetric, value: string | null) {
  if (value === null) return "Unknown"
  const formatter = metric === "change_pct" ? changeFormat : decimalFormat
  const number = Number(value)
  const formatted = Number.isFinite(number) ? formatter.format(number) : value
  return <span title={value}>{formatted}{metric === "change_pct" ? "%" : ""}</span>
}

function sourceCell(row: ScreenerRow) {
  const source = row.source
  return <>
    {source && <>
      <span className="market-screener-source" title={source.basis ?? undefined}>
        {[source.provider, source.source].filter(Boolean).join(" · ") || "Saved snapshot"}
      </span>
      <small>
        <span title={source.snapshot_id}>{source.snapshot_id.slice(0, 8)}</span>
        {source.fetched_at && <> · Captured <time dateTime={source.fetched_at} title={source.fetched_at}>{source.fetched_at.slice(0, 10)}</time></>}
      </small>
      {source.calendar_origin && <small>{source.calendar_origin === "retained" ? "Retained" : "Installed"} calendar</small>}
    </>}
    {row.status !== "available" && <small>{rowStatus[row.status]}</small>}
  </>
}

export function MarketScreener({ visibleSymbols }: { visibleSymbols: ReadonlySet<string> }) {
  const { getClient } = useApplication()
  const [result, setResult] = useState<ScreenerResult | null>(null)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState("")
  const visibleRows = result?.rows.filter(row => visibleSymbols.has(row.symbol)) ?? []

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const fields = new FormData(event.currentTarget)
    const session = String(fields.get("session") ?? "")
    const readPair = (metric: ScreenerMetric) => ({
      min: String(fields.get(`${metric}-min`) ?? "") || null,
      max: String(fields.get(`${metric}-max`) ?? "") || null,
    })
    const bounds: ScreenerRequest["bounds"] = {
      close: readPair("close"),
      change_pct: readPair("change_pct"),
      volume: readPair("volume"),
    }
    setResult(null)
    setError("")
    for (const { key, label } of metrics) {
      const { min, max } = bounds[key]
      if (min !== null && max !== null && Number(min) > Number(max)) {
        setError(`${label} minimum must be at or below its maximum.`)
        return
      }
    }
    const api = getClient()
    if (typeof api?.get_market_screener !== "function") {
      setError("Open HARNS in the desktop app to screen saved prices.")
      return
    }
    setPending(true)
    try {
      const data = await unwrapDesktop(api.get_market_screener({ session, bounds }))
      if (data.session !== session) throw new Error("The returned results are for a different session.")
      setResult(data)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setPending(false)
    }
  }

  return <details open className="market-screener">
    <summary>Screener</summary>
    <form onSubmit={run} onChange={() => { setResult(null); setError("") }}>
      <fieldset disabled={pending} className="market-screener-criteria">
        <label className="field"><span>Session date</span><input type="date" name="session" required /></label>
        {metrics.map(metric => <fieldset className="market-screener-bounds" key={metric.key}>
          <legend>{metric.label}</legend>
          <div>{boundKeys.map(bound => <label className="field" key={bound}>
            <span className="screen-reader-only">{metric.label} {bound === "min" ? "minimum" : "maximum"}</span>
            <input type="number" step="any" min={"min" in metric ? metric.min : undefined} name={`${metric.key}-${bound}`} placeholder={bound === "min" ? "Min" : "Max"} />
          </label>)}</div>
        </fieldset>)}
        <button type="submit" className="secondary-button">Run screen</button>
      </fieldset>
    </form>
    <p className="market-muted">Uses saved snapshots and the directory filters. Bounds exclude unknown values for that metric.</p>
    {pending && <p role="status" className="market-muted">Reading retained prices…</p>}
    {error && <p role="alert" className="market-error">{error}</p>}
    {result && <>
      <p role="status" className="market-muted">
        <time dateTime={result.session}>{result.session}</time> · {visibleRows.length} {visibleRows.length === 1 ? "match" : "matches"}
      </p>
      {visibleRows.length > 0 && <div className="table-wrap">
        <table className="data-table" aria-label={`Screener results for ${result.session}`}>
          <thead><tr>
            <th scope="col">Ticker</th>
            {metrics.map(metric => <th scope="col" key={metric.key}>{metric.label}</th>)}
            <th scope="col">Source</th>
          </tr></thead>
          <tbody>{visibleRows.map(row => <tr key={row.symbol}>
            <th scope="row">{row.symbol}</th>
            <td>{displayMetric("close", row.close)}</td>
            <td>{displayMetric("change_pct", row.change_pct)}
              {row.previous_session && <small>vs <time dateTime={row.previous_session}>{row.previous_session}</time></small>}
            </td>
            <td>{displayMetric("volume", row.volume)}</td>
            <td>{sourceCell(row)}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    </>}
  </details>
}
