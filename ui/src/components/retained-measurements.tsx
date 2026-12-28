import { useApplication } from "@/lib/application-client"
import { useEffect, useState } from "react"
import { desktopError, unwrapDesktop, type JsonValue, type MeasurementCatalog, type MeasurementFilters, type MeasurementPage, type MeasurementSource } from "@/lib/desktop"
import { formatMeasurement, measuredCounts } from "@/lib/report-presentation"

const pageSize = 20
const emptyFilters: MeasurementFilters = { family: null, cohort: null, period: null, horizon: null }
type Query = { filters: MeasurementFilters; offset: number; history: number[] }
type Load<T> = { data: T } | { error: string } | null

const names: Record<string, string> = {
  all: "All events",
  full: "Full period",
  in_sample: "In sample",
  out_of_sample: "Out of sample",
  bollinger_lower_touch: "Bollinger lower-band touch",
  confirmed_rsi_trough_high_volume: "Confirmed RSI trough and high volume",
  bearish_supertrend_below_cloud: "Bearish Supertrend below cloud",
}

function wording(value: string): string {
  return names[value] ?? value.replaceAll("_", " ")
}

function cell(value: JsonValue | undefined): string {
  if (value == null) return "Unavailable"
  return typeof value === "object" ? JSON.stringify(value) : String(value)
}

function selectorLabel(value: JsonValue | undefined): string {
  return typeof value === "string" ? wording(value) : cell(value)
}

export function RetainedMeasurements({ runId, reportDigest }: { runId: string; reportDigest: string | null }) {
  const { getClient } = useApplication()
  const [catalog, setCatalog] = useState<Load<MeasurementCatalog>>(null)
  const [catalogRetry, setCatalogRetry] = useState(0)
  const [query, setQuery] = useState<Query>({ filters: emptyFilters, offset: 0, history: [] })
  const [reply, setReply] = useState<{ query: Query; result: Load<MeasurementPage> } | null>(null)
  const ready = catalog && "data" in catalog ? catalog.data : null
  const result = reply?.query === query ? reply.result : null

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const api = getClient()
        if (!api || typeof api.get_measurement_catalog !== "function") throw new Error("The desktop measurement reader is unavailable.")
        const data = await unwrapDesktop(api.get_measurement_catalog({ run_id: runId }))
        if (data.run_id !== runId || (data.report_digest !== null && data.report_digest !== reportDigest)
          || (data.status === "available" && !data.report_digest)) {
          throw new Error("This run's report changed. Reopen the run to view its measurements.")
        }
        if (active) setCatalog({ data })
      } catch (error) {
        if (active) setCatalog({ error: desktopError(error) })
      }
    }
    void load()
    return () => { active = false }
  }, [runId, reportDigest, catalogRetry, getClient])

  useEffect(() => {
    if (ready?.status !== "available" || !ready.report_digest) return
    let active = true
    const digest = ready.report_digest
    async function load() {
      try {
        const api = getClient()
        if (!api || typeof api.get_measurement_summaries !== "function") throw new Error("The desktop measurement reader is unavailable.")
        const data = await unwrapDesktop(api.get_measurement_summaries({
          run_id: runId, report_digest: digest, filters: query.filters, offset: query.offset, limit: pageSize,
        }))
        if (data.run_id !== runId || data.report_digest !== digest) {
          throw new Error("This run's report changed. Reopen the run to view its measurements.")
        }
        if (active) setReply({ query, result: { data } })
      } catch (error) {
        if (active) setReply({ query, result: { error: desktopError(error) } })
      }
    }
    void load()
    return () => { active = false }
  }, [ready, runId, query, getClient])

  function update(filters: Partial<MeasurementFilters>) {
    setQuery(current => ({ filters: { ...current.filters, ...filters }, offset: 0, history: [] }))
  }

  const cohorts = ready
    ? [...new Set(ready.families.filter(item => query.filters.family === null || item.family === query.filters.family).flatMap(item => item.cohorts))]
    : []
  const technical = ready?.workflow === "technical_event_catalog_study"
  const page = result && "data" in result ? result.data : null
  return <section className="surface" aria-label="Retained measurements">
    <h3>Measurements</h3>
    {!catalog && <p role="status">Loading measurement catalog…</p>}
    {catalog && "error" in catalog && <>
      <p className="notice is-error" role="alert">{catalog.error}</p>
      <button type="button" className="secondary-button" onClick={() => {
        setCatalog(null)
        setCatalogRetry(value => value + 1)
      }}>Retry catalog</button>
    </>}
    {ready && ready.status !== "available" && <MeasurementStatus source={ready} />}
    {ready?.status === "available" && <>
      <div className="form-grid" role="group" aria-label="Measurement filters">
        {technical && <>
          <label className="field"><span>Event family</span><select value={query.filters.family ?? ""} onChange={event => update({ family: event.target.value || null, cohort: null })}>
            <option value="">Any family</option>
            {ready.families.map(item => <option key={item.family} value={item.family}>{wording(item.family)}</option>)}
          </select></label>
          <label className="field"><span>Cohort</span><select value={query.filters.cohort ?? ""} onChange={event => update({ cohort: event.target.value || null })}>
            <option value="">Any cohort</option>
            {cohorts.map(cohort => <option key={cohort} value={cohort}>{wording(cohort)}</option>)}
          </select></label>
        </>}
        <label className="field"><span>Period</span><select value={query.filters.period ?? ""} onChange={event => update({ period: event.target.value || null })}>
          <option value="">Any period</option>
          {ready.periods.map(period => <option key={period} value={period}>{wording(period)}</option>)}
        </select></label>
        {technical && <label className="field"><span>Horizon</span><select value={query.filters.horizon ?? ""} onChange={event => update({ horizon: event.target.value ? Number(event.target.value) : null })}>
          <option value="">Any horizon</option>
          {ready.horizons.map(horizon => <option key={horizon} value={horizon}>{horizon} {horizon === 1 ? "session" : "sessions"}</option>)}
        </select></label>}
      </div>
      {!result && <p role="status">Loading measurements…</p>}
      {result && "error" in result && <>
        <p className="notice is-error" role="alert">{result.error}</p>
        <button type="button" className="secondary-button" onClick={() => setQuery(current => ({ ...current }))}>Retry measurements</button>
      </>}
      {page && page.status !== "available" && <MeasurementStatus source={page} />}
      {page?.status === "available" && <>
        <p role="status">{page.matched_count === 0
          ? `No matching rows out of ${page.full_catalog_count} saved summaries.`
          : `Showing ${query.offset + 1}–${query.offset + page.returned_count} of ${page.matched_count} matching rows · ${page.full_catalog_count} saved summaries.`}</p>
        {page.rows.length > 0 && <>
          <MeasurementChart page={page} technical={technical} />
          <MeasurementTable page={page} technical={technical} />
        </>}
        {(query.history.length > 0 || page.next_offset !== null) && <div className="form-actions" role="group" aria-label="Measurement pages">
          <button type="button" className="secondary-button" disabled={query.history.length === 0} onClick={() => setQuery(current => ({
            ...current, offset: current.history.at(-1) ?? 0, history: current.history.slice(0, -1),
          }))}>Previous</button>
          <button type="button" className="secondary-button" disabled={page.next_offset === null} onClick={() => {
            const next = page.next_offset
            if (next !== null) setQuery(current => ({ ...current, offset: next, history: [...current.history, current.offset] }))
          }}>Next</button>
        </div>}
      </>}
    </>}
    {ready && (ready.report_digest || ready.source_run_id) && <details>
      <summary>Source details</summary>
      <dl className="detail-grid">
        <div><dt>Financial run</dt><dd className="source-id">{ready.source_run_id ?? "Unavailable"}</dd></div>
        <div><dt>Report SHA-256</dt><dd className="source-id">{ready.report_digest ?? "Unavailable"}</dd></div>
        {ready.snapshot_ids.length > 0 && <div><dt>Snapshots</dt><dd className="source-id">{ready.snapshot_ids.join(", ")}</dd></div>}
      </dl>
    </details>}
  </section>
}

function MeasurementStatus({ source }: { source: MeasurementSource }) {
  return <>
    <p className="notice is-warning" role="status">{source.status === "blocked"
      ? "Source quality checks blocked these measurements."
      : "No completed measurements are available for this run."}</p>
    {source.blocked_reasons.length > 0 && <ul>{source.blocked_reasons.map(reason => <li key={reason}>{wording(reason)}</li>)}</ul>}
  </>
}

function MeasurementChart({ page, technical }: { page: MeasurementPage; technical: boolean }) {
  const rows = page.rows.slice(0, 6).flatMap(({ index, summary }) => {
    const values = measuredCounts(summary.completed, technical
      ? [summary.within_window_positive, summary.endpoint_positive] : [summary.full_pattern_matches])
    if (!values) return []
    const title = technical
      ? [selectorLabel(summary.family), selectorLabel(summary.cohort), selectorLabel(summary.period), `${cell(summary.horizon)} sessions`].join(" · ")
      : selectorLabel(summary.period)
    return [{ index, title, ...values }]
  })
  if (!rows.length) return null
  const labels = technical ? ["Within window", "At endpoint"] : ["Pattern matches"]
  return <figure className="measurement-chart">
    <figcaption>{technical ? "Favorable outcomes" : "Weekday pattern outcomes"}{page.rows.length > 6 ? " · first six rows on this page" : ""}</figcaption>
    {rows.map(row => <div key={row.index}>
      <strong>{row.title}</strong>
      {row.positives.map((value, index) => <div className="measurement-bar" key={labels[index]}>
        <span>{labels[index]}</span>
        <meter min={0} max={row.completed} value={value} aria-label={`${row.title}, ${labels[index]}`} />
        <small>{value.toLocaleString()} of {row.completed.toLocaleString()} completed</small>
      </div>)}
    </div>)}
  </figure>
}

function MeasurementTable({ page, technical }: { page: MeasurementPage; technical: boolean }) {
  return <div className="table-wrap"><table className="data-table">
    <caption className="screen-reader-only">Saved measurement rows</caption>
    <thead><tr>
      {technical && <><th scope="col">Event family</th><th scope="col">Cohort</th></>}
      <th scope="col">Period</th>
      {technical ? <th scope="col">Sessions</th> : <th scope="col">Selected weeks</th>}
      <th scope="col">Completed</th>
      {technical ? <><th scope="col">Favorable within window</th><th scope="col">Favorable at endpoint</th></> : <th scope="col">Full pattern matches</th>}
      <th scope="col">Incomplete</th>
      <th scope="col">Mean return{page.return_unit && ` (${page.return_unit})`}</th>
      <th scope="col">Details</th>
    </tr></thead>
    <tbody>{page.rows.map(({ index, summary }) => <tr key={index}>
      {technical && <><td>{selectorLabel(summary.family)}</td><td>{selectorLabel(summary.cohort)}</td></>}
      <td>{selectorLabel(summary.period)}</td>
      <td>{cell(technical ? summary.horizon : summary.selected)}</td>
      <td>{cell(summary.completed)}</td>
      {technical ? <><td>{cell(summary.within_window_positive)}</td><td>{cell(summary.endpoint_positive)}</td></> : <td>{cell(summary.full_pattern_matches)}</td>}
      <td>{cell(summary.incomplete)}</td>
      <td title={cell(summary.mean_return)}>{formatMeasurement(summary.mean_return)}</td>
      <td><details>
        <summary>Source row {index + 1}</summary>
        <dl className="detail-grid">{Object.entries(summary).map(([name, value]) => <div key={name}>
          <dt>{wording(name)}</dt><dd>{cell(value)}</dd>
        </div>)}</dl>
      </details></td>
    </tr>)}</tbody>
  </table></div>
}
