import { useApplication } from "@/lib/application-client"
import { useEffect, useState, type FormEvent } from "react"
import { ArrowRight, Database, FlaskConical, MessageSquare, Search, Star } from "lucide-react"
import { AssetHistoryView } from "@/components/asset-history"
import { matchesMarketQuery } from "@/lib/market-search"
import { MarketPricesForm } from "@/components/market-prices-form"
import { MarketRegistryUpdate } from "@/components/market-registry-update"
import { MarketScreener } from "@/components/market-screener"
import { SavedMarketFilters } from "@/components/saved-market-filters"
import {
  desktopError, inclusiveSnapshotEnd, unwrapDesktop,
  type Asset, type AssetCatalog, type AssetHistory, type AssetHistoryRequest, type AssetRange,
  type AssetSources, type AssetStudy, type MarketFilter, type Snapshot,
} from "@/lib/desktop"
import "./markets-workspace.css"

type MarketActions = {
  onStudy: (snapshot: Snapshot, range: AssetRange) => void
  onDiscuss: (snapshot: Snapshot, question?: string) => void
  onOpenRun: (runId: string) => void
}
type Loaded<T> = { data: T } | { error: string }

const captureTime = new Intl.DateTimeFormat("en", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC", hourCycle: "h23",
})
const quickRanges = [
  { label: "30 days", days: 30 },
  { label: "90 days", days: 90 },
  { label: "180 days", days: 180 },
  { label: "All", days: null },
] as const

function snapshotLabel(snapshot: Snapshot): string {
  return `${snapshot.start} – ${inclusiveSnapshotEnd(snapshot)}${snapshot.rejected ? " · Rejected" : ""}`
}

function recentRange(available: AssetRange, days: number | null): AssetRange {
  if (days === null) return available
  const start = new Date(`${available.as_of}T00:00:00Z`)
  start.setUTCDate(start.getUTCDate() - days + 1)
  const startDate = start.toISOString().slice(0, 10)
  return { start: startDate < available.start ? available.start : startDate, as_of: available.as_of }
}

function useSources(symbol: string, active: boolean, refresh: number): Loaded<AssetSources> | null {
  const { getClient } = useApplication()
  const [reply, setReply] = useState<{ symbol: string; refresh: number; result: Loaded<AssetSources> } | null>(null)
  useEffect(() => {
    if (!active || !symbol) return
    let live = true
    async function load() {
      try {
        const api = getClient()
        if (typeof api?.get_asset_sources !== "function") throw new Error("Connect the HARNS desktop app to read retained sources.")
        const data = await unwrapDesktop(api.get_asset_sources({ symbol }))
        if (live) setReply({ symbol, refresh, result: { data } })
      } catch (error) {
        if (live) setReply({ symbol, refresh, result: { error: desktopError(error) } })
      }
    }
    void load()
    return () => { live = false }
  }, [symbol, active, refresh, getClient])
  return reply?.symbol === symbol && reply.refresh === refresh ? reply.result : null
}

function SavedQuote({ symbol, active, onSelect }: { symbol: string; active: boolean; onSelect: () => void }) {
  const { getClient } = useApplication()
  const sources = useSources(symbol, active, 0)
  const snapshot = sources && "data" in sources ? sources.data.snapshots.find(item => !item.rejected) : null
  const [history, setHistory] = useState<AssetHistory | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => {
    const api = getClient()
    if (!active || !snapshot || !api) return
    let live = true
    const range = recentRange({ start: snapshot.start, as_of: inclusiveSnapshotEnd(snapshot) }, 30)
    unwrapDesktop(api.get_asset_history({ ...range, snapshot_id: snapshot.snapshot_id, compare_snapshot_id: null }))
      .then(value => { if (live && value.snapshot.snapshot_id === snapshot.snapshot_id) { setHistory(value); setError(false) } })
      .catch(() => { if (live) setError(true) })
    return () => { live = false }
  }, [active, snapshot, getClient])
  const rows = history?.snapshot.snapshot_id === snapshot?.snapshot_id ? history?.rows ?? [] : []
  const latest = rows.filter(row => row.close !== null).at(-1)
  const prices = rows.flatMap(row => row.close === null ? [] : [Number(row.close)])
  const min = Math.min(...prices), span = Math.max(...prices) - min
  const line = rows.map((row, i) => row.close === null ? "" :
    `${!i || rows[i-1].close === null ? "M" : "L"}${150*i/Math.max(1,rows.length-1)},${span ? 31-28*(Number(row.close)-min)/span : 17}`).join(" ")
  return <button className="market-quote" type="button" onClick={onSelect}>
    <strong>{symbol}</strong><span>{latest ? `${latest.close} ${history?.currency}` : error || (sources && !snapshot) ? "No close available" : "Loading…"}</span>
    {latest && <><svg viewBox="0 0 150 34" preserveAspectRatio="none" aria-hidden="true"><path d={line} /></svg><small>Close · {latest.date}</small></>}
  </button>
}

export function MarketsWorkspace({ active, ...actions }: { active: boolean } & MarketActions) {
  const { getClient, onReady } = useApplication()
  const [catalog, setCatalog] = useState<Loaded<AssetCatalog> | null>(null)
  const [screening, setScreening] = useState(false)
  const [query, setQuery] = useState("")
  const [savedOnly, setSavedOnly] = useState(false)
  const [watchlistOnly, setWatchlistOnly] = useState(false)
  const [savingWatch, setSavingWatch] = useState(false)
  const [watchError, setWatchError] = useState("")
  const [symbol, setSymbol] = useState("")
  const [retry, setRetry] = useState(0)
  const [discovering, setDiscovering] = useState(false)
  const [discovery, setDiscovery] = useState<{ query: string; text: string; error: boolean } | null>(null)
  useEffect(() => {
    if (!active) return
    let live = true
    async function load() {
      try {
        const api = getClient()
        if (typeof api?.get_asset_catalog !== "function") throw new Error("Open HARNS in the desktop app to browse the BIST instruments.")
        const data = await unwrapDesktop(api.get_asset_catalog())
        if (live) {
          setCatalog({ data })
          setSymbol(current => data.assets.some(asset => asset.symbol === current)
            ? current
            : data.assets.find(asset => asset.aliases.includes(current))?.symbol
              ?? data.symbols_with_prices[0] ?? data.assets[0]?.symbol ?? "")
        }
      } catch (error) {
        if (live) setCatalog({ error: desktopError(error) })
      }
    }
    const unsubscribe = onReady(() => { void load() })
    void load()
    return () => { live = false; unsubscribe() }
  }, [active, retry, getClient, onReady])
  const data = catalog && "data" in catalog ? catalog.data : null
  const assets = data?.assets ?? []
  const savedSymbols = new Set(data?.symbols_with_prices)
  const watched = new Set(data?.watched_symbols)
  function matchingAssets(criteria: Omit<MarketFilter, "name">) {
    const search = criteria.query.trim()
    return assets.filter(asset => (asset.listing_status === "listed" || !!search || savedSymbols.has(asset.symbol) || watched.has(asset.symbol))
      && (!criteria.saved_prices || savedSymbols.has(asset.symbol))
      && (!criteria.watchlist_only || watched.has(asset.symbol))
      && matchesMarketQuery(asset, search))
  }
  const criteria = { query, saved_prices: savedOnly, watchlist_only: watchlistOnly }
  const filtered = matchingAssets(criteria)
  const asset = assets.find(item => item.symbol === symbol)

  async function discover() {
    const api = getClient()
    const search = query.trim()
    if (discovering || search.length < 2 || !api?.discover_market_instruments) return
    setDiscovering(true)
    setDiscovery(null)
    try {
      const result = await unwrapDesktop(api.discover_market_instruments({ query: search, authorized: true }))
      const message = result.changed ? `${result.changed} instruments added to search.` : "No new instruments found for this search."
      setDiscovery({ query: search, text: result.has_more ? `${message} Narrow your search for more results.` : message, error: false })
      setRetry(value => value + 1)
    } catch (failure) {
      setDiscovery({ query: search, text: desktopError(failure), error: true })
    } finally {
      setDiscovering(false)
    }
  }

  async function toggleWatch(ticker: string) {
    const api = getClient()
    if (savingWatch || !api?.set_asset_watched) return
    const selected = !watched.has(ticker)
    setSavingWatch(true)
    setWatchError("")
    try {
      const saved = await unwrapDesktop(api.set_asset_watched({ symbol: ticker, watched: selected }))
      if (saved.symbol !== ticker || saved.watched !== selected) {
        throw new Error("The watchlist change could not be confirmed.")
      }
      setCatalog(current => {
        if (!current || !("data" in current)) return current
        const symbols = new Set(current.data.watched_symbols)
        if (selected) symbols.add(ticker)
        else symbols.delete(ticker)
        return { data: { ...current.data, watched_symbols: [...symbols] } }
      })
    } catch (error) {
      setWatchError(desktopError(error))
    } finally {
      setSavingWatch(false)
    }
  }

  return <div className="workspace-page finance-workspace">
    <header className="workspace-heading"><h1>Market overview</h1>
      {assets.length > 0 && <label className="market-search">
        <Search size={15} aria-hidden="true" />
        <span className="screen-reader-only">Search ticker, company or sector</span>
        <input type="search" maxLength={80} placeholder="Search ticker, company or sector" value={query} onChange={event => setQuery(event.target.value)} />
      </label>}
    </header>
      {assets.length > 0 && <div className="market-directory-filters" role="group" aria-label="Instrument list">
        <button type="button" aria-pressed={!screening && !watchlistOnly} onClick={() => { setWatchlistOnly(false); setScreening(false) }}>BIST Markets</button>
        <button type="button" aria-pressed={!screening && watchlistOnly} onClick={() => {
          setScreening(false)
          setWatchlistOnly(true)
          if (!watched.has(symbol) && watched.size) {
            const first = assets.find(item => watched.has(item.symbol))
            if (first) setSymbol(first.symbol)
          }
        }}>Watchlist <span aria-hidden="true">{watched.size}</span></button>
        <button type="button" aria-pressed={screening} onClick={() => setScreening(true)}>Screener</button>
      </div>}
    {data && data.symbols_with_prices.length > 0 && !screening && <section className="market-quotes" aria-label="Saved market prices">
      {data.symbols_with_prices.slice(0,4).map(ticker => <SavedQuote key={ticker} symbol={ticker} active={active} onSelect={() => { setSymbol(ticker); setWatchlistOnly(false); setQuery("") }} />)}
    </section>}
    <div className="markets-workspace">
    <aside className="market-directory" aria-label="BIST instrument directory">
      <div className="market-directory-header">
        <h2>BIST instruments</h2>
        {assets.length > 0 && <span>{assets.filter(asset => asset.listing_status === "listed").length} listed</span>}
      </div>
      {query.trim().length >= 2 && getClient()?.discover_market_instruments && <div>
        <button type="button" className="secondary-button" disabled={discovering} onClick={() => void discover()}>
          {discovering ? "Searching…" : "Search OpenFIGI"}
        </button>
        <p className="market-muted">Sends this search to OpenFIGI. Use a public ticker or company name.</p>
        {discovery?.query === query.trim() && <p role={discovery.error ? "alert" : "status"}>{discovery.text}</p>}
      </div>}
      {data && getClient()?.sync_market_registry && <MarketRegistryUpdate lastSync={data.listing_sync_at}
        onUpdated={() => setRetry(value => value + 1)} />}
      {assets.length > 0 && <label className="market-saved-filter">
        <input type="checkbox" checked={savedOnly} onChange={event => setSavedOnly(event.target.checked)} />
        With saved prices <span>{savedSymbols.size}</span>
      </label>}
      {assets.length > 0 && <SavedMarketFilters filters={data?.saved_filters ?? []} current={criteria}
        onApply={filter => {
          setQuery(filter.query)
          setSavedOnly(filter.saved_prices)
          setWatchlistOnly(filter.watchlist_only)
          const results = matchingAssets(filter)
          if (results.length && !results.some(item => item.symbol === symbol)) setSymbol(results[0].symbol)
        }}
        onSaved={filter => setCatalog(current => current && "data" in current ? {
          data: { ...current.data, saved_filters: [
            ...(current.data.saved_filters ?? []).filter(item => item.name !== filter.name), filter,
          ].sort((a, b) => a.name.localeCompare(b.name)) },
        } : current)}
        onRemoved={name => setCatalog(current => current && "data" in current ? {
          data: { ...current.data, saved_filters: current.data.saved_filters.filter(item => item.name !== name) },
        } : current)}
      />}
      {watchError && <p role="alert" className="market-error">{watchError}</p>}
      {filtered.length > 0 && <ul className="market-instruments">{filtered.map(item => <li key={item.symbol}>
        <button className="market-instrument-select" type="button" aria-pressed={symbol === item.symbol} onClick={() => setSymbol(item.symbol)}>
          <strong>{item.symbol}{savedSymbols.has(item.symbol) && <small title="Saved prices" aria-label="Saved prices">●</small>}</strong>
          <span title={item.name}>{item.name}</span>
        </button>
        <button className="market-watch" type="button" aria-label={`Watch ${item.symbol}`}
          aria-pressed={watched.has(item.symbol)} disabled={savingWatch || !getClient()?.set_asset_watched}
          title={watched.has(item.symbol) ? "Remove from watchlist" : "Add to watchlist"}
          onClick={() => void toggleWatch(item.symbol)}>
          <Star size={16} aria-hidden="true" />
        </button>
      </li>)}</ul>}
      {assets.length > 0 && !filtered.length && <p className="market-muted" role="status">
        {watchlistOnly && !watched.size ? "Go to All and star an instrument to follow it."
          : savedOnly && !savedSymbols.size ? "No prices saved yet." : "No matching instruments."}
      </p>}
    </aside>
    <section className="market-detail" aria-label="Selected BIST instrument">
      {!catalog && <p role="status">Loading the BIST instruments…</p>}
      {catalog && "error" in catalog && <div className="market-empty">
        <p role="alert">{catalog.error}</p>
        <button type="button" className="secondary-button" onClick={() => setRetry(value => value + 1)}>Retry directory</button>
      </div>}
      {catalog && "data" in catalog && !asset && <p role="status">The instrument directory is empty.</p>}
      {!screening && asset && data && <MarketAsset key={asset.symbol} asset={asset} assets={assets} active={active} limits={data} onSelect={setSymbol} onPricesChanged={() => setRetry(value => value + 1)} {...actions} />}
      {screening && assets.length > 0 && <MarketScreener visibleSymbols={new Set(filtered.map(item => item.symbol))} />}
    </section>
    </div>
  </div>
}

function MarketAsset({ asset, assets, active, limits, onSelect, onPricesChanged, onOpenRun, ...actions }: {
  asset: Asset
  assets: Asset[]
  active: boolean
  limits: AssetCatalog
  onSelect: (symbol: string) => void
  onPricesChanged: () => void
} & MarketActions) {
  const [adding, setAdding] = useState(false)
  const [notice, setNotice] = useState("")
  const [refresh, setRefresh] = useState(0)
  const [selectedId, setSelectedId] = useState("")
  const response = useSources(asset.symbol, active, refresh)
  const sources = response && "data" in response ? response.data : null
  const snapshots = sources?.snapshots ?? []
  const selected = snapshots.find(item => item.snapshot_id === selectedId)
    ?? snapshots.find(item => !item.rejected)
    ?? snapshots[0]
  const capturedAt = selected?.fetched_at ? Date.parse(selected.fetched_at) : NaN
  return <>
    <header className="market-instrument-header">
      <div><h2>{asset.symbol} · {asset.name}</h2><p>{[asset.sector_label, asset.currency,
        asset.listing_status === "delisted" ? "Delisted" : asset.listing_status === "unverified" ? "Listing status unverified" : ""].filter(Boolean).join(" · ")}</p></div>
      {asset.listing_status === "listed" && <button type="button" className="secondary-button" aria-expanded={adding} onClick={() => setAdding(value => !value)}><Database size={14} aria-hidden="true" />{adding ? "Hide price form" : selected ? "Refresh prices" : "Get prices"}</button>}
    </header>
    {adding && <MarketPricesForm asset={asset} limits={limits} previous={selected} onSaved={(snapshot, message) => {
      setSelectedId(snapshot.snapshot_id)
      setAdding(false)
      setNotice(message)
      setRefresh(value => value + 1)
      onPricesChanged()
    }} />}
    {notice && <p role="status" className="market-muted">{notice}</p>}
    {!response && <p role="status">Loading retained sources…</p>}
    {response && "error" in response && <div className="market-empty">
      <p role="alert">{response.error}</p>
      <button type="button" className="secondary-button" onClick={() => setRefresh(value => value + 1)}>Retry sources</button>
    </div>}
    {sources && !selected && <div className="market-empty">
      <Database size={24} aria-hidden="true" />
      <h2>No retained prices for {asset.symbol}</h2>
      <p>{asset.listing_status === "delisted" ? "This listing no longer trades." : asset.listing_status === "unverified"
        ? "Import an exchange listing update before retrieving prices." : "Get daily prices to open the chart and start research."}</p>
    </div>}
    {selected && <>
      <div className="market-source-bar">
        {snapshots.length > 1 && <details><summary>Saved price sources</summary>
          <label className="field"><span>Choose an interval</span><select value={selected.snapshot_id} onChange={event => setSelectedId(event.target.value)}>
            {snapshots.map(snapshot => <option key={snapshot.snapshot_id} value={snapshot.snapshot_id}>{snapshotLabel(snapshot)}</option>)}
          </select></label>
        </details>}
        <div className="market-capture-date">
          <span>{selected.provider === "yahoo" ? "Yahoo Finance" : selected.source ?? "Source unspecified"}</span>
          {selected.delivery === "end_of_day" && <span>End-of-day feed</span>}
          {selected.basis && <span>{selected.basis === "unadjusted-traded-ohlc" ? "Unadjusted prices" : "Split-adjusted · dividends excluded"}</span>}
          {Number.isFinite(capturedAt) && <span>Captured <time dateTime={selected.fetched_at ?? undefined}>{captureTime.format(capturedAt)} UTC</time></span>}
        </div>
      </div>
      {selected.rejected ? <div className="market-empty">
        <h2>These prices did not pass validation</h2>
        {selected.diagnostics.length > 0 && <details><summary>Validation details</summary><ul>{selected.diagnostics.map((item, index) => <li key={index}>
          {item.code.replaceAll("_", " ")}{item.session_date && ` · ${item.session_date}`}
        </li>)}</ul></details>}
      </div> : <AssetSeries key={selected.snapshot_id} snapshot={selected} assets={assets} active={active}
        latestSession={limits.latest_scheduled_session} onSelect={onSelect} {...actions} />}
      <SavedAssetStudies studies={sources?.studies.filter(study => study.snapshot_id === selected.snapshot_id) ?? []} scanLimit={sources?.study_scan_limit} onOpenRun={onOpenRun} />
    </>}
  </>
}

function AssetSeries({ snapshot, assets, active, latestSession, onSelect, onDiscuss, onStudy }: {
  snapshot: Snapshot
  assets: Asset[]
  active: boolean
  latestSession?: string | null
  onSelect: (symbol: string) => void
} & Omit<MarketActions, "onOpenRun">) {
  const { getClient } = useApplication()
  const initialRange = { start: snapshot.start, as_of: inclusiveSnapshotEnd(snapshot) }
  const [range, setRange] = useState<AssetRange>(initialRange)
  const [rangePreset, setRangePreset] = useState<string | null>("All")
  const [comparisonTicker, setComparisonTicker] = useState("")
  const [comparisonId, setComparisonId] = useState("")
  const [bands, setBands] = useState(false)
  const [request, setRequest] = useState<AssetHistoryRequest>({ ...initialRange, snapshot_id: snapshot.snapshot_id, compare_snapshot_id: null })
  const [reply, setReply] = useState<{ request: AssetHistoryRequest; result: Loaded<AssetHistory> } | null>(null)
  const [question, setQuestion] = useState("")
  const [formError, setFormError] = useState("")
  const comparisonSources = useSources(comparisonTicker, active, 0)
  const comparisons = comparisonSources && "data" in comparisonSources ? comparisonSources.data.snapshots.filter(item => !item.rejected) : []
  const comparison = comparisons.find(item => item.snapshot_id === comparisonId) ?? comparisons[0]
  const compareId = comparison?.snapshot_id ?? null
  const result = reply?.request === request ? reply.result : null
  const history = result && "data" in result ? result.data : null
  const lastPriceDate = history?.rows.findLast(row => row.close !== null)?.date
  const lastRequestedSession = history?.rows.at(-1)?.date
  const comparisonEnd = comparison ? inclusiveSnapshotEnd(comparison) : initialRange.as_of
  const availableRange = {
    start: comparison && comparison.start > initialRange.start ? comparison.start : initialRange.start,
    as_of: comparisonEnd < initialRange.as_of ? comparisonEnd : initialRange.as_of,
  }
  const dirty = request.start !== range.start || request.as_of !== range.as_of
    || request.compare_snapshot_id !== compareId || Boolean(comparisonTicker && !compareId)
  const canStudy = !!history && !dirty && history.start < history.as_of && history.study_calendar_matches && history.rows.some(row => row.close !== null)
  useEffect(() => {
    if (!active) return
    let live = true
    async function load() {
      try {
        const api = getClient()
        if (typeof api?.get_asset_history !== "function") throw new Error("The desktop price reader is unavailable.")
        const data = await unwrapDesktop(api.get_asset_history(request))
        if (data.snapshot.snapshot_id !== request.snapshot_id || data.start !== request.start || data.as_of !== request.as_of
          || (data.comparison?.snapshot_id ?? null) !== request.compare_snapshot_id) {
          throw new Error("The returned history does not match the selected snapshots and dates.")
        }
        if (live) setReply({ request, result: { data } })
      } catch (error) {
        if (live) setReply({ request, result: { error: desktopError(error) } })
      }
    }
    void load()
    return () => { live = false }
  }, [active, request, getClient])
  function applyRange(next: AssetRange, preset: string | null = null) {
    setFormError("")
    if (next.start > next.as_of) {
      setFormError("Choose a start on or before the cutoff.")
      return
    }
    if (comparison && (next.start < comparison.start || next.as_of >= comparison.end_exclusive)) {
      setFormError("Keep both dates inside the comparison snapshot’s retained interval.")
      return
    }
    setRange(next)
    setRangePreset(preset)
    setRequest({ ...next, snapshot_id: snapshot.snapshot_id, compare_snapshot_id: compareId })
  }
  function selectRange(event: FormEvent) {
    event.preventDefault()
    applyRange(range)
  }
  return <section className="market-plot-panel" aria-label="Price history">
    <details className="market-chart-options">
      <summary>Custom dates &amp; comparison</summary>
    <form className="market-range" onSubmit={selectRange}>
      <label className="field"><span>From</span><input required type="date" min={snapshot.start} max={inclusiveSnapshotEnd(snapshot)} value={range.start} onChange={event => setRange(current => ({ ...current, start: event.target.value }))} /></label>
      <label className="field"><span>Cutoff (inclusive)</span><input required type="date" min={snapshot.start} max={inclusiveSnapshotEnd(snapshot)} value={range.as_of} onChange={event => setRange(current => ({ ...current, as_of: event.target.value }))} /></label>
      <label className="field"><span>Compare ticker</span><select value={comparisonTicker} onChange={event => {
        setComparisonTicker(event.target.value); setComparisonId(""); setFormError("")
      }}>
        <option value="">None</option>
        {assets.filter(item => `${item.symbol}.IS` !== snapshot.symbol && item.symbol !== snapshot.symbol).map(item => <option value={item.symbol} key={item.symbol}>{item.symbol}</option>)}
      </select></label>
      {comparison && <label className="field"><span>Comparison snapshot</span><select value={compareId ?? ""} onChange={event => setComparisonId(event.target.value)}>
        {comparisons.map(item => <option key={item.snapshot_id} value={item.snapshot_id}>{snapshotLabel(item)}</option>)}
      </select></label>}
      <button type="submit" className="secondary-button" disabled={Boolean(comparisonTicker && !compareId) || availableRange.start > availableRange.as_of}>Apply range</button>
    </form>
    </details>
    {availableRange.start <= availableRange.as_of && <div className="market-quick-ranges" role="group" aria-label="Quick date ranges">
      {quickRanges.map(({ label, days }) => <button key={label} type="button"
        disabled={Boolean(comparisonTicker && !compareId)}
        aria-pressed={!dirty && rangePreset === label}
        onClick={() => applyRange(recentRange(availableRange, days), label)}>{label}</button>)}
    </div>}
    {availableRange.start > availableRange.as_of && <p role="status" className="market-muted">These captures have no overlapping dates.</p>}
    {comparisonTicker && !comparisonSources && <p role="status" className="market-muted">Loading comparison sources…</p>}
    {comparisonSources && "error" in comparisonSources && <p role="alert" className="market-error">{comparisonSources.error}</p>}
    {comparisonTicker && comparisonSources && "data" in comparisonSources && !comparison && <div className="market-comparison-empty">
      <span>No accepted prices for {comparisonTicker}.</span>
      <button type="button" className="text-button" onClick={() => onSelect(comparisonTicker)}>Open instrument</button>
    </div>}
    {formError && <p role="alert" className="market-error">{formError}</p>}
    {!result && <p role="status" className="market-loading">Reading retained price history…</p>}
    {result && "error" in result && <div className="market-empty"><p role="alert">{result.error}</p></div>}
    {history && <>
      <div className="market-plot-heading">
        <h2>Daily prices</h2>
        <label className="market-overlay"><input type="checkbox" checked={bands} onChange={event => setBands(event.target.checked)} />Bollinger bands</label>
      </div>
      <p className="market-muted">{lastPriceDate ? <>Last available close <time dateTime={lastPriceDate}>{lastPriceDate}</time>
        {lastRequestedSession && lastPriceDate < lastRequestedSession ? " · Stale for the selected range"
          : latestSession && lastPriceDate < latestSession ? " · Historical range" : ""}</> : "No closing price is available in this range."}</p>
      <div className="market-research-actions">
        <button type="button" className="secondary-button" onClick={() => onDiscuss(history.snapshot)} disabled={dirty}><MessageSquare size={14} aria-hidden="true" />Discuss source</button>
        <button type="button" className="action-button" onClick={() => onStudy(history.snapshot, { start: history.start, as_of: history.as_of })} disabled={!canStudy}><FlaskConical size={14} aria-hidden="true" />Open in Research</button>
      </div>
      {!history.study_calendar_matches && <p className="market-quality">{history.basis === "unadjusted-traded-ohlc" ? "Unadjusted price movements can include corporate actions. Use split-adjusted prices for research." : "Choose prices with a calendar compatible with the study dates."}</p>}
      {history.start === history.as_of && <p className="market-muted">Choose a longer range to set an in-sample and out-of-sample split.</p>}
      {dirty && <p role="status" className="market-muted">Apply the selected range and sources to update the chart.</p>}
      <AssetHistoryView key={`${history.snapshot.snapshot_id}:${history.comparison?.snapshot_id ?? ""}:${history.start}:${history.as_of}`} history={history} bands={bands} />
      <form className="market-question" onSubmit={event => {
        event.preventDefault()
        if (dirty || !question.trim()) return
        onDiscuss(history.snapshot, question.trim())
        setQuestion("")
      }}>
        <input aria-label="Question about the selected price snapshot" placeholder={`Ask about ${history.snapshot.symbol} prices…`} value={question} onChange={event => setQuestion(event.target.value)} />
        <button className="secondary-button" disabled={dirty || !question.trim()}>Open in chat <ArrowRight size={14} /></button>
      </form>

    </>}
  </section>
}

function SavedAssetStudies({ studies, scanLimit, onOpenRun }: {
  studies: AssetStudy[]
  scanLimit: number | undefined
  onOpenRun: (runId: string) => void
}) {
  return <section className="market-studies" aria-label="Saved studies for this snapshot">
    <h2>Saved studies</h2>
    {!studies.length && <p className="market-muted">No studies for this snapshot in the recent history{scanLimit && ` (${scanLimit} runs)`}.</p>}
    {studies.length > 0 && <ul>{studies.map(study => <li key={study.run_id}>
      <button type="button" onClick={() => onOpenRun(study.run_id)}>
        <strong>{study.kind === "technical-events" ? "Technical study" : study.kind === "weekday" ? "Weekday study" : study.kind.replaceAll("_", " ")}</strong>
        <span>Through {study.as_of}{study.assessment && ` · ${study.assessment.replaceAll("_", " ").toLowerCase()}`}</span>
        <ArrowRight size={14} aria-hidden="true" />
      </button>
    </li>)}</ul>}
  </section>
}
