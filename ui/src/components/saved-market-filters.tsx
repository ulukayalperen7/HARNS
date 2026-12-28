import { useApplication } from "@/lib/application-client"
import { useState, type FormEvent } from "react"
import { Plus, Trash2 } from "lucide-react"
import { desktopError, unwrapDesktop, type MarketFilter } from "@/lib/desktop"

export function SavedMarketFilters({ filters, current, onApply, onSaved, onRemoved }: {
  filters: MarketFilter[]
  current: Omit<MarketFilter, "name">
  onApply: (filter: MarketFilter) => void
  onSaved: (filter: MarketFilter) => void
  onRemoved: (name: string) => void
}) {
  const { getClient } = useApplication()
  const [selected, setSelected] = useState("")
  const [name, setName] = useState("")
  const [naming, setNaming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const selectedFilter = filters.find(item => item.name === selected)
  const applied = selectedFilter?.query === current.query.trim()
    && selectedFilter.saved_prices === current.saved_prices
    && selectedFilter.watchlist_only === current.watchlist_only
  const api = getClient()
  if (!api?.save_market_filter || !api.remove_market_filter) return null

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!api || busy || !name.trim()) return
    setBusy(true)
    setError("")
    const payload = { ...current, name: name.trim(), query: current.query.trim() }
    try {
      const saved = await unwrapDesktop(api.save_market_filter(payload))
      if (saved.name !== payload.name || saved.query !== payload.query
        || saved.saved_prices !== payload.saved_prices || saved.watchlist_only !== payload.watchlist_only) {
        throw new Error("The saved filter could not be confirmed.")
      }
      onSaved(saved)
      setSelected(saved.name)
      setName("")
      setNaming(false)
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setBusy(false)
    }
  }

  async function remove() {
    if (!api || !selectedFilter || busy) return
    setBusy(true)
    setError("")
    try {
      const result = await unwrapDesktop(api.remove_market_filter({ name: selectedFilter.name }))
      if (result.name !== selectedFilter.name) throw new Error("The removal could not be confirmed.")
      onRemoved(result.name)
      setSelected("")
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <div className="market-saved-views">
    <div className="market-saved-views-row">
      {filters.length > 0 && <label className="field">
        <span className="screen-reader-only">Saved filters</span>
        <select value={applied ? selected : ""} disabled={busy} onChange={event => {
          const filter = filters.find(item => item.name === event.target.value)
          if (!filter) return
          setError("")
          setSelected(filter.name)
          onApply(filter)
        }}>
          <option value="" disabled>Saved filters</option>
          {filters.map(filter => <option key={filter.name} value={filter.name}>{filter.name}</option>)}
        </select>
      </label>}
      <button type="button" className="text-button" aria-expanded={naming} disabled={busy}
        onClick={() => { setError(""); setNaming(value => !value) }}>
        <Plus size={14} aria-hidden="true" />{filters.length ? "Save" : "Save filters"}
      </button>
      {selectedFilter && applied && <button type="button" className="market-remove-filter" aria-label={`Remove filter ${selectedFilter.name}`}
        title="Remove saved filter" disabled={busy} onClick={() => void remove()}>
        <Trash2 size={15} aria-hidden="true" />
      </button>}
    </div>
    {naming && <form className="market-saved-views-row" onSubmit={save}>
      <label className="field"><span className="screen-reader-only">Filter name</span>
        <input type="text" placeholder="Filter name" maxLength={48} required value={name}
          disabled={busy} onChange={event => setName(event.target.value)} />
      </label>
      <button type="submit" className="secondary-button" disabled={busy || !name.trim()}>Save</button>
    </form>}
    {error && <p className="market-error" role="alert">{error}</p>}
  </div>
}
