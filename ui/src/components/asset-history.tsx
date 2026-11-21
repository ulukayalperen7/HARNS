import { useEffect, useEffectEvent, useId, useRef, useState } from "react"
import type { AssetHistory, AssetHistoryRow } from "@/lib/desktop"

const left = 12
const right = 68
const pageSize = 25
const axisValue = new Intl.NumberFormat("en", { maximumFractionDigits: 4 })
const headlinePrice = new Intl.NumberFormat("en", { minimumFractionDigits: 2, maximumFractionDigits: 4 })

function chartNumber(value: string | null): number | null {
  if (value === null) return null
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function readValue(value: string | null): string {
  return value ?? "Unavailable"
}

function drawHistory(canvas: HTMLCanvasElement, history: AssetHistory, bands: boolean, selected: number) {
  const width = canvas.clientWidth
  const height = canvas.clientHeight
  if (width <= left + right || height < 120) return
  const context = canvas.getContext("2d")
  if (!context) return
  const scale = window.devicePixelRatio || 1
  canvas.width = Math.round(width * scale)
  canvas.height = Math.round(height * scale)
  context.setTransform(scale, 0, 0, scale, 0, 0)

  const styles = getComputedStyle(canvas)
  const color = (name: string) => styles.getPropertyValue(`--market-${name}`).trim()
  const { rows } = history
  const close = rows.map(row => chartNumber(row.close))
  const comparison = rows.map(row => chartNumber(row.comparison_close))
  const lower = bands ? rows.map(row => chartNumber(row.bb_lower)) : []
  const middle = bands ? rows.map(row => chartNumber(row.bb_middle)) : []
  const upper = bands ? rows.map(row => chartNumber(row.bb_upper)) : []
  const values = [...close, ...comparison, ...lower, ...middle, ...upper].filter(value => value !== null)
  if (!values.length) return
  const minimum = Math.min(...values)
  const maximum = Math.max(...values)
  const padding = Math.max((maximum - minimum) * .08, maximum * .002, .001)
  const high = maximum + padding
  const low = minimum - padding
  const plotTop = 16
  const volumeTop = height - 82
  const plotBottom = volumeTop - 12
  const volumeBottom = height - 29
  const plotWidth = width - left - right
  const x = (index: number) => left + plotWidth * (rows.length === 1 ? .5 : index / (rows.length - 1))
  const y = (value: number) => plotTop + (high - value) / (high - low) * (plotBottom - plotTop)

  context.font = "10px ui-monospace, Menlo, monospace"
  context.textBaseline = "middle"
  context.fillStyle = color("axis")
  context.strokeStyle = color("grid")
  for (let tick = 0; tick <= 4; tick += 1) {
    const fraction = tick / 4
    const tickY = plotTop + (plotBottom - plotTop) * fraction
    context.beginPath()
    context.moveTo(left, tickY)
    context.lineTo(width - right, tickY)
    context.stroke()
    context.fillText(axisValue.format(high - (high - low) * fraction), width - right + 8, tickY, right - 11)
  }
  context.beginPath()
  context.moveTo(left, volumeTop)
  context.lineTo(width - right, volumeTop)
  context.stroke()

  const volume = rows.map(row => chartNumber(row.volume))
  const maxVolume = Math.max(1, ...volume.map(value => value ?? 0))
  const barWidth = Math.min(10, Math.max(1, plotWidth / rows.length * .68))
  volume.forEach((value, index) => {
    if (value === null) {
      context.fillStyle = color("gap")
      context.fillRect(x(index) - 1, volumeBottom - 2, 2, 2)
      return
    }
    context.fillStyle = color("volume")
    const barHeight = value / maxVolume * (volumeBottom - volumeTop - 3)
    context.fillRect(x(index) - barWidth / 2, volumeBottom - barHeight, barWidth, barHeight)
  })

  const line = (series: (number | null)[], stroke: string, weight: number, dash: number[] = []) => {
    if (!series.length) return
    context.strokeStyle = stroke
    context.lineWidth = weight
    context.setLineDash(dash)
    context.beginPath()
    series.forEach((value, index) => {
      if (value === null) return
      if (series[index - 1] == null) {
        context.moveTo(x(index), y(value))
        if (series[index + 1] == null) context.lineTo(x(index) + 1, y(value))
      } else context.lineTo(x(index), y(value))
    })
    context.stroke()
    context.setLineDash([])
  }
  line(lower, color("band"), 1, [3, 4])
  line(middle, color("band"), 1, [1, 4])
  line(upper, color("band"), 1, [3, 4])
  line(comparison, color("comparison"), 1.6, [6, 3])
  line(close, color("close"), 2)

  const displayed = rows[selected]
  if (displayed) {
    const activeX = x(selected)
    context.strokeStyle = color("axis")
    context.lineWidth = 1
    context.setLineDash([2, 4])
    context.beginPath()
    context.moveTo(activeX, plotTop)
    context.lineTo(activeX, volumeBottom)
    context.stroke()
    context.setLineDash([])
    const value = close[selected]
    if (value !== null) {
      context.fillStyle = color("close")
      context.beginPath()
      context.arc(activeX, y(value), 3.5, 0, 2 * Math.PI)
      context.fill()
    }
  }

  const slots = width > 680 ? 6 : width > 480 ? 4 : 3
  const tickIndices = new Set(Array.from({ length: slots }, (_, index) => Math.round((rows.length - 1) * index / (slots - 1))))
  context.fillStyle = color("axis")
  for (const index of tickIndices) {
    const date = rows[index].date
    const label = width <= 480 && slots > 2 ? date.slice(5) : date
    const textWidth = context.measureText(label).width
    const tickX = Math.max(left, Math.min(width - right - textWidth, x(index) - textWidth / 2))
    context.fillText(label, tickX, height - 13)
  }
}

export function AssetHistoryView({ history, bands }: { history: AssetHistory; bands: boolean }) {
  const { rows } = history
  const keyboardHint = useId()
  const canvas = useRef<HTMLCanvasElement>(null)
  const [cursor, setCursor] = useState<number | null>(null)
  const latest = rows.findLastIndex(row => row.close !== null)
  const latestClose = latest < 0 ? null : chartNumber(rows[latest].close)
  const closeLabel = latestClose !== null && latestClose >= 0.0001
    ? headlinePrice.format(latestClose)
    : rows[latest]?.close
  const displayed = rows[cursor ?? latest]
  const plotted = latest >= 0 || rows.some(row => row.comparison_close !== null)
  const unknownVolume = rows.filter(row => row.close !== null && row.volume === null).length

  const repaint = useEffectEvent(() => {
    if (canvas.current) drawHistory(canvas.current, history, bands, cursor ?? -1)
  })
  useEffect(() => {
    const element = canvas.current
    if (!element) return
    const paint = () => repaint()
    const size = new ResizeObserver(paint)
    size.observe(element)
    const theme = matchMedia("(prefers-color-scheme: dark)")
    theme.addEventListener("change", paint)
    paint()
    return () => {
      size.disconnect()
      theme.removeEventListener("change", paint)
    }
  }, [])
  useEffect(() => { repaint() }, [history, bands, cursor])

  return <>
    <dl className="market-metadata">
      <div><dt>Latest saved close</dt><dd>{latest < 0 ? "Unavailable" : <><strong>{closeLabel} {history.currency}</strong><time dateTime={rows[latest].date}>{rows[latest].date}</time></>}</dd></div>
    </dl>
    {!history.point_in_time_eligible && <p className="market-quality">Historical source eligibility is unverified.</p>}
    {plotted ? <>
      <div className="market-chart">
        <div className="market-legend" aria-label="Chart legend">
          <span className="market-legend-close">{history.snapshot.symbol} close · {history.price_unit === "quote-per-share" ? `${history.currency} per share` : history.price_unit.replaceAll("_", " ")}</span>
          {history.comparison && <span className="market-legend-comparison">{history.comparison.symbol} close</span>}
          {bands && <span className="market-legend-band">Bollinger bands</span>}
          <span className="market-legend-volume">Volume{history.volume_unit && ` · ${history.volume_unit.replaceAll("_", " ")}`}</span>
        </div>
        <canvas ref={canvas} role="img" aria-label="Retained daily closes and volume. Values are listed in the price table below." aria-describedby={keyboardHint} tabIndex={0}
          onPointerLeave={() => setCursor(null)}
          onPointerMove={event => {
            const bounds = event.currentTarget.getBoundingClientRect()
            const fraction = (event.clientX - bounds.left - left) / Math.max(1, bounds.width - left - right)
            setCursor(Math.max(0, Math.min(rows.length - 1, Math.round(fraction * (rows.length - 1)))))
          }}
          onKeyDown={event => {
            if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return
            event.preventDefault()
            setCursor(current => Math.max(0, Math.min(rows.length - 1, (current ?? Math.max(latest, 0)) + (event.key === "ArrowLeft" ? -1 : 1))))
          }} />
        <div className="market-chart-reading">
          <span className="market-chart-values" role="status">
            {displayed && <>
              <time dateTime={displayed.date}>{displayed.date}</time>
              <span>Close <strong>{readValue(displayed.close)}</strong></span>
              <span>Volume <strong>{readValue(displayed.volume)}</strong></span>
              {history.comparison && <span>{history.comparison.symbol} <strong>{readValue(displayed.comparison_close)}</strong></span>}
            </>}
          </span>
          <span id={keyboardHint} className="market-chart-keyboard">Use ← or → to move between sessions.</span>
        </div>
      </div>
      {unknownVolume > 0 && <p className="market-muted">Volume unavailable for {unknownVolume} retained {unknownVolume === 1 ? "session" : "sessions"}. Dots mark unavailable values.</p>}
    </> : <p className="market-empty">No retained closes in this range.</p>}
    {rows.length > 0 && <HistoryTable history={history} bands={bands} />}
    <details className="market-provenance">
      <summary>Chart details and sources</summary>
      <dl className="detail-grid">
              <div><dt>Chart cutoff</dt><dd><time dateTime={history.as_of}>{history.as_of}</time></dd></div>
      <div><dt>Price basis</dt><dd>{history.basis === "provider-split-adjusted-dividend-exclusive-latest-vintage" ? "Split-adjusted · dividends excluded" : history.basis}</dd></div>
      <div><dt>Missing market sessions</dt><dd>{history.missing_sessions}{history.comparison && ` · ${history.comparison.symbol} ${history.comparison_missing_sessions ?? "Unavailable"}`}</dd></div>
        <div><dt>Price snapshot</dt><dd className="source-id">{history.snapshot.snapshot_id}</dd></div>
        {history.comparison && <div><dt>Comparison snapshot</dt><dd className="source-id">{history.comparison.snapshot_id}</dd></div>}
        <div><dt>Chart calendar</dt><dd>{history.calendar_origin === "retained" ? "Retained schedule" : "Installed schedule"} · {history.calendar_id}<small className="source-id">{history.calendar_digest}</small></dd></div>
        {history.comparison_calendar_origin && <div><dt>Comparison calendar</dt><dd>{history.comparison_calendar_origin === "retained" ? "Retained schedule" : "Installed schedule"}</dd></div>}
      </dl>
    </details>
  </>
}

function HistoryTable({ history, bands }: { history: AssetHistory; bands: boolean }) {
  const [page, setPage] = useState(0)
  const end = history.rows.length - page * pageSize
  const start = Math.max(0, end - pageSize)
  const rows = history.rows.slice(start, end).reverse()
  const columns: { name: string; field: Exclude<keyof AssetHistoryRow, "date"> }[] = [
    { name: "Open", field: "open" }, { name: "High", field: "high" }, { name: "Low", field: "low" },
    { name: "Close", field: "close" }, { name: "Volume", field: "volume" },
  ]
  if (history.comparison) columns.push({ name: `${history.comparison.symbol} close`, field: "comparison_close" })
  if (bands) columns.push({ name: "Bollinger lower", field: "bb_lower" }, { name: "Bollinger middle", field: "bb_middle" }, { name: "Bollinger upper", field: "bb_upper" })
  return <details className="market-history">
    <summary>Price history table</summary>
    <div className="table-wrap" role="region" aria-label="Retained OHLCV table" tabIndex={0}>
      <table className="data-table">
        <caption className="screen-reader-only">Daily prices in {history.price_unit.replaceAll("_", " ")} through {history.as_of}</caption>
        <thead><tr><th scope="col">Session</th>{columns.map(column => <th scope="col" key={column.field}>{column.name}</th>)}</tr></thead>
        <tbody>{rows.map(row => <tr key={row.date}><th scope="row"><time dateTime={row.date}>{row.date}</time></th>
          {columns.map(column => <td key={column.field}>{readValue(row[column.field])}</td>)}
        </tr>)}</tbody>
      </table>
    </div>
    <div className="market-table-pages" aria-label="Price table pages" role="group">
      <p role="status">{start + 1}–{end} of {history.rows.length} sessions</p>
      <button className="secondary-button" type="button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Newer</button>
      <button className="secondary-button" type="button" disabled={start === 0} onClick={() => setPage(value => value + 1)}>Older</button>
    </div>
  </details>
}
