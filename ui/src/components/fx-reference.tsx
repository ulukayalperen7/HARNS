import { useEffect, useRef, useState, type FormEvent } from "react"
import { useApplication } from "@/lib/application-client"
import {
  desktopError, shiftCalendarDate, unwrapDesktop,
  type FxCatalog, type FxHistory, type FxListing, type FxReport, type FxReportSummary,
} from "@/lib/desktop"

type Range = { start: string; end: string }
const display = new Intl.NumberFormat("en", { maximumSignificantDigits: 8 })

function ReferenceChart({ history }: { history: FxHistory }) {
  if (!history.rows.length) return <p role="status">There are no published rates in this interval.</p>
  const rates = history.rows.map(row => Number(row.rate))
  const low = Math.min(...rates)
  const high = Math.max(...rates)
  const day = (value: string) => Date.parse(value + "T00:00:00Z")
  const start = day(history.start)
  const timeline = day(history.end) - start
  const points = history.rows.map((row, index) => {
    const x = timeline ? 16 + (day(row.day) - start) / timeline * 596 : 314
    const y = high === low ? 77 : 14 + (high - rates[index]) / (high - low) * 126
    return { x, y }
  })
  return <figure className="fx-chart">
    <svg width="100%" viewBox="0 0 640 155" role="img" aria-label={`${history.symbol} daily ECB reference rates`}>
      <path d="M16 141H612" stroke="currentColor" opacity=".2" />
      <polyline points={points.map(({ x, y }) => `${x},${y}`).join(" ")} fill="none" stroke="currentColor" strokeWidth="2" />
      {points.length === 1 && <circle cx={points[0].x} cy={points[0].y} r="4" fill="currentColor" />}
    </svg>
    <figcaption>{history.start} – {history.end} · {history.currency} per euro · {history.rows.length} published rates</figcaption>
  </figure>
}

function recent(today: string): Range {
  return { start: shiftCalendarDate(today, -89), end: today }
}

export function FxMarketsView({ active, onResearch }: { active: boolean; onResearch: (history: FxHistory) => void }) {
  const { getClient, onReady } = useApplication()
  const [catalog, setCatalog] = useState<FxCatalog | null>(null)
  const [catalogError, setCatalogError] = useState("")
  const [catalogRetry, setCatalogRetry] = useState(0)
  const [query, setQuery] = useState("")
  const [asset, setAsset] = useState<FxListing | null>(null)
  const [draft, setDraft] = useState<Range | null>(null)
  const [requested, setRequested] = useState<Range | null>(null)
  const [followLatest, setFollowLatest] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [history, setHistory] = useState<FxHistory | null>(null)
  const [rateMessage, setRateMessage] = useState("")
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!active) return
    let current = true
    async function load() {
      const api = getClient()
      if (!api?.get_fx_catalog) {
        if (current) setCatalogError("Open the native HARNS app to load ECB rates.")
        return
      }
      try {
        const result = await unwrapDesktop(api.get_fx_catalog({ refresh: true }))
        if (current) {
          setCatalog(result)
          setCatalogError(result.warning ?? "")
        }
      } catch (failure) {
        if (current) setCatalogError(desktopError(failure))
      }
    }
    const unsubscribe = onReady(() => { void load() })
    void load()
    const interval = window.setInterval(() => { void load() }, 15 * 60 * 1000)
    return () => { current = false; unsubscribe(); window.clearInterval(interval) }
  }, [active, catalogRetry, getClient, onReady])

  useEffect(() => {
    if (!active || !followLatest || !catalog || !requested || requested.end >= catalog.today) return
    const range = recent(catalog.today)
    setDraft(range)
    setRequested(range)
  }, [active, catalog, followLatest, requested])

  useEffect(() => {
    if (!active || !asset || !requested) return
    let current = true
    async function load() {
      const api = getClient()
      if (!api?.get_fx_rates || !asset || !requested) return
      setLoading(true)
      setRateMessage("")
      try {
        const result = await unwrapDesktop(api.get_fx_rates({
          currency: asset.currency, ...requested, attempt_id: crypto.randomUUID(), refresh: true,
        }))
        if (current) {
          setHistory(result.history)
          setRateMessage(result.warning ?? "")
        }
      } catch (failure) {
        if (current) setRateMessage(desktopError(failure))
      } finally {
        if (current) setLoading(false)
      }
    }
    void load()
    const interval = window.setInterval(() => { void load() }, 15 * 60 * 1000)
    return () => { current = false; window.clearInterval(interval) }
  }, [active, asset, requested, refresh, getClient])

  const assets = (catalog?.listings ?? []).filter(item =>
    `${item.symbol} ${item.name}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()),
  )
  const displayDate = history?.rows.at(-1)
  const feedDate = catalog?.listings.find(item => item.currency === asset?.currency)?.latest
  const stale = displayDate && feedDate && history && history.end >= feedDate && displayDate.day < feedDate
  function select(item: FxListing) {
    if (!catalog) return
    setAsset(item)
    setHistory(null)
    const historic = item.latest !== null && item.latest < shiftCalendarDate(catalog.today, -30)
    const range = recent(historic && item.latest ? item.latest : catalog.today)
    setFollowLatest(!historic)
    setDraft(range)
    setRequested(range)
  }
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!draft) return
    if (draft.start > draft.end) {
      setRateMessage("Choose a start date on or before the end date.")
      return
    }
    if (draft.start !== requested?.start || draft.end !== requested?.end) setHistory(null)
    setRequested({ ...draft })
    setRefresh(value => value + 1)
  }

  return <div className="workspace-page finance-workspace">
    <header className="workspace-heading">
      <h1>Foreign exchange</h1>
      <label className="market-search">
        <span className="screen-reader-only">Search ECB currency pairs</span>
        <input type="search" maxLength={80} value={query} onChange={event => setQuery(event.target.value)} placeholder="Search currency or pair" />
      </label>
    </header>
    <p className="market-muted">European Central Bank reference rates · Daily on publication days · Quote currency per euro</p>
    {!catalog && !catalogError && <p role="status">Loading the ECB currency directory…</p>}
    {catalogError && <p role="alert">{catalogError} <button className="text-button" type="button" onClick={() => setCatalogRetry(value => value + 1)}>Retry directory</button></p>}
    <div className="markets-workspace">
      <aside className="market-directory" aria-label="ECB currency pairs">
        <ul className="market-instruments">{assets.map(item => <li key={item.currency}>
          <button className="market-instrument-select" type="button" aria-pressed={asset?.currency === item.currency} onClick={() => select(item)}>
            <strong>{item.symbol}</strong><span title={item.name}>{item.name}</span>
            {item.latest && <small>Last published {item.latest}</small>}
          </button>
        </li>)}</ul>
        {catalog && !assets.length && <p role="status">No matching euro reference-rate series.</p>}
      </aside>
      <section className="market-detail" aria-label="ECB reference-rate history">
        {!asset && catalog && <p>Choose an ECB pair to view its published rate history.</p>}
        {asset && draft && <><h2>{asset.symbol}</h2>
          <form className="market-range" onSubmit={submit}>
            <label className="field"><span>From</span><input type="date" required value={draft.start} max={draft.end} onChange={event => { setFollowLatest(false); setDraft({ ...draft, start: event.target.value }) }} /></label>
            <label className="field"><span>Through</span><input type="date" required value={draft.end} min={draft.start} max={catalog?.today} onChange={event => { setFollowLatest(false); setDraft({ ...draft, end: event.target.value }) }} /></label>
            <button type="submit" className="secondary-button" disabled={loading}>Refresh rates</button>
          </form>
          {loading && <p role="status">Loading rates…</p>}
          {rateMessage && <p role="alert">{rateMessage}</p>}
          {history && <>
            {displayDate && <p>Last rate in range <strong>{display.format(Number(displayDate.rate))} {history.currency}</strong> · {displayDate.day}{stale ? " · Behind the latest ECB publication" : ""}</p>}
            <ReferenceChart history={history} />
            <p className="market-muted">Source {history.source} · Saved {new Date(history.fetched_at).toLocaleString()} · Reference rates for information only</p>
            <button className="action-button" disabled={history.rows.length < 2 || loading} type="button" onClick={() => onResearch(history)}>Open in Research</button>
          </>}
        </>}
      </section>
    </div>
  </div>
}

function ReportDetails({ report }: { report: FxReport }) {
  return <div>
    <h3>{report.symbol} reference-rate analysis</h3>
    <p>{report.first_day} – {report.last_day} · {report.observations} published observations</p>
    <dl className="detail-grid">
      <div><dt>Change over observed period</dt><dd>{display.format(Number(report.change_percent))}%</dd></div>
      <div><dt>First rate</dt><dd>{report.first_rate}</dd></div>
      <div><dt>Last rate</dt><dd>{report.last_rate}</dd></div>
      <div><dt>Observed range</dt><dd>{report.minimum} – {report.maximum} {report.currency} per euro</dd></div>
    </dl>
    <p>{report.limitation}</p>
    <p>Source {report.source}</p>
    <details><summary>Source evidence</summary>
      <p><a href={report.source_url} target="_blank" rel="noreferrer">ECB series download</a></p>
      <dl><dt>Capture SHA-256</dt><dd className="source-id">{report.capture.digest}</dd></dl>
    </details>
  </div>
}

export function FxResearch({ history, onReports }: { history: FxHistory; onReports: () => void }) {
  const { getClient } = useApplication()
  const [report, setReport] = useState<FxReport | null>(null)
  const [working, setWorking] = useState(false)
  const [error, setError] = useState("")
  const attempt = useRef<string | null>(null)
  async function analyze() {
    const api = getClient()
    if (!api?.analyze_fx_reference || working) return
    setWorking(true)
    setError("")
    try {
      attempt.current ??= crypto.randomUUID()
      setReport(await unwrapDesktop(api.analyze_fx_reference({
        attempt_id: attempt.current, snapshot_id: history.snapshot_id, start: history.start, end: history.end,
      })))
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setWorking(false)
    }
  }
  return <div className="workspace-page research-panel">
    <header className="product-page-heading"><h1>Analyze {history.symbol}</h1>
      <p>Measure the change and observed range using the saved ECB reference rates.</p></header>
    <section className="surface"><ReferenceChart history={history} />
      {error && <p role="alert">{error}</p>}
      {report ? <><ReportDetails report={report} /><button className="secondary-button" type="button" onClick={onReports}>Open saved reports</button></>
        : <button className="action-button" disabled={working} type="button" onClick={() => void analyze()}>{working ? "Analyzing…" : "Run and save analysis"}</button>}
    </section>
  </div>
}

export function FxReports() {
  const { getClient } = useApplication()
  const [items, setItems] = useState<FxReportSummary[]>([])
  const [report, setReport] = useState<FxReport | null>(null)
  const [error, setError] = useState("")
  const [loading, setLoading] = useState(false)
  useEffect(() => {
    const api = getClient()
    if (!api?.get_fx_reports) return
    let live = true
    unwrapDesktop(api.get_fx_reports()).then(
      value => { if (live) setItems(value) },
      failure => { if (live) setError(desktopError(failure)) },
    )
    return () => { live = false }
  }, [getClient])
  async function open(item: FxReportSummary) {
    const api = getClient()
    if (!api?.replay_fx_reference) return
    setLoading(true)
    setError("")
    setReport(null)
    try {
      setReport(await unwrapDesktop(api.replay_fx_reference({ run_id: item.run_id })))
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setLoading(false)
    }
  }
  if (!items.length && !error) return null
  return <section className="surface" aria-label="Saved FX reports">
    <h2>FX reference-rate reports</h2>
    <ul>{items.map(item => <li key={item.run_id}><button className="text-button" disabled={loading} type="button" onClick={() => void open(item)}>{item.symbol} · {item.first_day} – {item.last_day}</button></li>)}</ul>
    {loading && <p role="status">Verifying and replaying the report…</p>}
    {error && <p role="alert">{error}</p>}
    {report && <ReportDetails report={report} />}
  </section>
}
