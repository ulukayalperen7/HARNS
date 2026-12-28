import { useApplication } from "@/lib/application-client"
import { Archive, ArrowRight } from "lucide-react"
import { useRef, useState, type FormEvent } from "react"
import { ContextField } from "@/components/context-field"
import { desktopError, unwrapDesktop, type ObservedSourceImport, type ResearchContextCatalog, type ResearchContextKind, type ResearchContextRecord, type RetainedSourceManifest } from "@/lib/desktop"
import { contextCount } from "@/lib/fx-stock-study"
import { artifactReference, canonicalInstant, encodeLocalFile } from "@/lib/retained-source"

const contextLabels: Record<ResearchContextKind, string> = {
  macro_context: "FX context report", macro_bundle: "Macro bundle",
  context_selection: "Observed context selection", source_manifest: "News or speech manifest",
}
const stampHint = "Use ISO date and time with seconds and a UTC offset, such as 2024-09-18T18:00:00Z."
const maximumSourceBytes = 2 * 1024 * 1024
const sourceLimit = 32

type Props = {
  catalog: ResearchContextCatalog
  connected: boolean
  loading: boolean
  error: string
  onSaved: (record: ResearchContextRecord) => void
  onRefresh: () => void
}
type Workflow = "import" | "register" | "select"
type SourceBinding = { id: number; key: string; availability: string }

function referenceText(record: ResearchContextRecord) {
  return JSON.stringify(record.reference)
}
function label(value: string) {
  return value.replaceAll("_", " ").toLowerCase()
}
function optionalInstant(value: string, name: string) {
  return value.trim() ? canonicalInstant(value, name) : null
}

export function ResearchContextSources({ catalog, connected, loading, error, onSaved, onRefresh }: Props) {
  const { getClient } = useApplication()
  const [kind, setKind] = useState<ObservedSourceImport["source"]["kind"]>("news")
  const [title, setTitle] = useState("")
  const [sourceUrl, setSourceUrl] = useState("")
  const [published, setPublished] = useState("")
  const [retrieved, setRetrieved] = useState("")
  const [speaker, setSpeaker] = useState("")
  const [channel, setChannel] = useState("")
  const [duration, setDuration] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const upload = useRef<HTMLInputElement>(null)
  const [referenceKind, setReferenceKind] = useState<ResearchContextKind>("macro_context")
  const [referenceInput, setReferenceInput] = useState("")
  const [cutoff, setCutoff] = useState("")
  const [cutoffMacroKey, setCutoffMacroKey] = useState("")
  const [terms, setTerms] = useState("")
  const [maxItems, setMaxItems] = useState("20")
  const [maxBytes, setMaxBytes] = useState("8192")
  const [descriptive, setDescriptive] = useState(false)
  const [bindings, setBindings] = useState<SourceBinding[]>([{ id: 0, key: "", availability: "" }])
  const nextBinding = useRef(1)
  const saving = useRef(false)
  const [pending, setPending] = useState<Workflow | null>(null)
  const [message, setMessage] = useState<{ workflow: Workflow; error: boolean; text: string } | null>(null)
  const disabled = !connected || pending !== null

  function updateBinding(binding: SourceBinding, changes: Partial<Omit<SourceBinding, "id">>) {
    setBindings(current => current.map(item => item.id === binding.id ? { ...item, ...changes } : item))
  }

  async function save(workflow: Workflow, run: () => Promise<ResearchContextRecord>) {
    if (saving.current) return
    saving.current = true; setPending(workflow); setMessage(null)
    try {
      const row = await run()
      onSaved(row)
      const summary = row.kind === "source_manifest" ? ` · ${contextCount(row.item_count, "item")} · approval ${label(row.approval_status)}`
        : row.kind === "context_selection" ? ` · ${contextCount(row.selected_count, "claim")} · ${contextCount(row.excluded_source_count, "excluded source")}` : ""
      setMessage({ workflow, error: false, text: `${row.label} retained${summary}.` })
    } catch (failure) {
      setMessage({ workflow, error: true, text: desktopError(failure) })
    } finally {
      saving.current = false; setPending(null)
    }
  }

  function importSource(event: FormEvent) {
    event.preventDefault()
    void save("import", async () => {
      const api = getClient()
      if (!api?.import_observed_context) throw new Error("Local observed source import requires the native app.")
      if (!file || !file.size || file.size > maximumSourceBytes) throw new Error("Choose a local file between one byte and 2 MiB.")
      if (!title.trim() || !sourceUrl.startsWith("https://")) throw new Error("Enter a title and the public HTTPS source URL.")
      const durationSeconds = duration.trim()
      if (kind === "speech" && durationSeconds && (!/^\d+(?:\.\d+)?$/.test(durationSeconds) || !/[1-9]/.test(durationSeconds))) throw new Error("Enter a positive media duration in seconds.")
      const source = {
        kind, title: title.trim(), source_url: sourceUrl.trim(),
        declared_publication_at: optionalInstant(published, "Declared publication"),
        speaker: kind === "speech" ? speaker.trim() || null : null,
        channel: kind === "speech" ? channel.trim() || null : null,
        media_duration_seconds: kind === "speech" ? durationSeconds || null : null,
      }
      const retrieved_at = optionalInstant(retrieved, "Capture retrieval")
      const row = await unwrapDesktop(api.import_observed_context({ content_base64: await encodeLocalFile(file), source, retrieved_at }))
      setFile(null); setTitle(""); setSourceUrl(""); setPublished(""); setRetrieved(""); setSpeaker(""); setChannel(""); setDuration("")
      if (upload.current) upload.current.value = ""
      return row
    })
  }

  function registerSource(event: FormEvent) {
    event.preventDefault()
    void save("register", async () => {
      const api = getClient()
      if (!api?.register_research_context) throw new Error("Retained context registration requires the native app.")
      let value: unknown
      try { value = JSON.parse(referenceInput) } catch { throw new Error("Paste a valid artifact reference JSON object.") }
      const reference = artifactReference(value)
      const row = await unwrapDesktop(api.register_research_context({ kind: referenceKind, reference }))
      setReferenceInput("")
      return row
    })
  }

  function publishSelection(event: FormEvent) {
    event.preventDefault()
    void save("select", async () => {
      const api = getClient()
      if (!api?.select_observed_context) throw new Error("Publishing observed context requires the native app.")
      const sources = bindings.map(binding => {
        const source = catalog.source_manifests.find(row => row.reference.key === binding.key)
        if (!source) throw new Error("Choose a retained source for each entry.")
        return { manifest_ref: source.reference, assumed_available_at: descriptive ? optionalInstant(binding.availability, "Assumed source availability") : null }
      })
      const selectedTerms = terms.split(",").map(term => term.trim())
      if (selectedTerms.length > 8 || selectedTerms.some(term => term.length < 1 || term.length > 64) || new Set(selectedTerms.map(term => term.toLowerCase())).size !== selectedTerms.length) throw new Error("Enter one to eight distinct comma-separated terms of up to 64 characters each.")
      return unwrapDesktop(api.select_observed_context({
        sources, as_of: canonicalInstant(cutoff, "Selection cutoff"), terms: selectedTerms,
        max_items: Number(maxItems), max_text_bytes: Number(maxBytes), descriptive_observed: descriptive,
      }))
    })
  }

  function workflowMessage(workflow: Workflow) {
    return message?.workflow === workflow ? <p className={message.error ? "inline-error" : "field-hint"} role={message.error ? "alert" : "status"}>{message.text}</p> : null
  }

  function sourceOption(row: RetainedSourceManifest, binding: SourceBinding) {
    return <option key={row.reference.key} value={row.reference.key} disabled={bindings.some(item => item.id !== binding.id && item.key === row.reference.key)}>{row.label} · {row.reference.digest.slice(0, 8)}</option>
  }

  const reports = [...catalog.macro_contexts, ...catalog.macro_bundles, ...catalog.context_selections]
  return <section id="research-context" tabIndex={-1} aria-labelledby="research-context-title" className="surface research-context-sources">
    <div className="section-heading"><div><h2 id="research-context-title">Research context</h2><p>Retained FX and macro reports, news and speech, and dated claim selections.</p></div><Archive size={22} aria-hidden="true" /></div>
    {loading && <p role="status" className="field-hint">Reading retained context…</p>}
    {error && <p role="alert" className="inline-error">{error}</p>}
    {(catalog.omitted ?? 0) > 0 && <p className="field-hint">Some saved context artifacts failed verification and are unavailable.</p>}
    {catalog.truncated && <p className="field-hint">The catalog is bounded. Register an exact reference to locate other retained context.</p>}
    <div className="research-context-actions">
      <button type="button" className="secondary-button" disabled={!connected || loading || pending !== null} onClick={onRefresh}>Refresh context</button>
    </div>

    <details>
      <summary>Register a retained artifact reference</summary>
      <form onSubmit={registerSource}><fieldset disabled={disabled} className="research-context-form">
        <ContextField name="Artifact kind"><select value={referenceKind} onChange={event => setReferenceKind(event.target.value as ResearchContextKind)}>{Object.entries(contextLabels).map(([value, text]) => <option key={value} value={value}>{text}</option>)}</select></ContextField>
        <ContextField name="Artifact reference JSON" hint="Paste key, digest and byte size for an artifact already saved in this workspace."><textarea required rows={3} maxLength={4096} value={referenceInput} onChange={event => setReferenceInput(event.target.value)} /></ContextField>
        {workflowMessage("register")}
        <div className="form-actions"><button type="submit" className="secondary-button">{pending === "register" ? "Verifying…" : "Verify and register"}</button></div>
      </fieldset></form>
    </details>

    <details>
      <summary>Import local news or speech</summary>
      <form onSubmit={importSource}><fieldset disabled={disabled} className="research-context-form">
        <div className="form-grid">
          <ContextField name="Source type"><select value={kind} onChange={event => {
            setKind(event.target.value === "speech" ? "speech" : "news")
            setFile(null)
            if (upload.current) upload.current.value = ""
          }}><option value="news">News · plain text</option><option value="speech">Speech · WebVTT transcript</option></select></ContextField>
          <ContextField name="Local source file" hint={kind === "speech" ? "WebVTT transcript, maximum 2 MiB." : "UTF-8 plain text, maximum 2 MiB."}><input ref={upload} required type="file" accept={kind === "speech" ? ".vtt,text/vtt" : ".txt,text/plain"} onChange={event => setFile(event.target.files?.[0] ?? null)} /></ContextField>
          <ContextField name="Source title"><input required maxLength={500} value={title} onChange={event => setTitle(event.target.value)} /></ContextField>
          <ContextField name="Public HTTPS source URL"><input required type="url" maxLength={2048} value={sourceUrl} onChange={event => setSourceUrl(event.target.value)} /></ContextField>
          <ContextField name="Declared publication time" hint={`Optional. ${stampHint}`}><input type="text" maxLength={40} value={published} onChange={event => setPublished(event.target.value)} /></ContextField>
          <ContextField name="Declared capture retrieval time" hint={`Leave blank to record the import time. ${stampHint}`}><input type="text" maxLength={40} value={retrieved} onChange={event => setRetrieved(event.target.value)} /></ContextField>
        </div>
        {kind === "speech" && <div className="form-grid">
          <ContextField name="Speaker" hint="Optional."><input maxLength={500} value={speaker} onChange={event => setSpeaker(event.target.value)} /></ContextField>
          <ContextField name="Channel" hint="Optional."><input maxLength={500} value={channel} onChange={event => setChannel(event.target.value)} /></ContextField>
          <ContextField name="Declared media duration" hint="Optional, in seconds."><input inputMode="decimal" maxLength={32} value={duration} onChange={event => setDuration(event.target.value)} /></ContextField>
        </div>}
        <p className="field-hint">The original bytes are retained. The supplied publication, source approval, and historical eligibility remain unverified.</p>
        {workflowMessage("import")}
        <div className="form-actions"><button type="submit" className="secondary-button">{pending === "import" ? "Importing…" : "Import source"}</button></div>
      </fieldset></form>
    </details>

    <details>
      <summary>Publish an observed context selection</summary>
      <form onSubmit={publishSelection}><fieldset disabled={disabled} className="research-context-form">
        {!catalog.source_manifests.length && <p className="field-hint">Import or register news or speech to select claims.</p>}
        {catalog.macro_contexts.length > 0 && <ContextField name="Copy a retained FX cutoff"><select value={cutoffMacroKey} onChange={event => {
          const key = event.target.value
          const macro = catalog.macro_contexts.find(row => row.reference.key === key)
          setCutoffMacroKey(key)
          if (macro) setCutoff(macro.as_of)
        }}>
          <option value="">Choose an exact FX cutoff</option>{catalog.macro_contexts.map(row => <option key={row.reference.key} value={row.reference.key}>{row.label} · {row.as_of} · {label(row.mode)} · {row.reference.digest.slice(0, 8)}</option>)}
        </select></ContextField>}
        <div className="form-grid">
          <ContextField name="Selection cutoff" hint={stampHint}><input required maxLength={40} value={cutoff} onChange={event => { setCutoff(event.target.value); setCutoffMacroKey("") }} /></ContextField>
          <ContextField name="Literal search terms" hint="One to eight comma-separated terms."><input required maxLength={527} value={terms} onChange={event => setTerms(event.target.value)} /></ContextField>
          <ContextField name="Maximum claims"><input required type="number" min={1} max={100} step={1} value={maxItems} onChange={event => setMaxItems(event.target.value)} /></ContextField>
          <ContextField name="Text budget in bytes"><input required type="number" min={1} max={65536} step={1} value={maxBytes} onChange={event => setMaxBytes(event.target.value)} /></ContextField>
        </div>
        <label className="consent-field"><input type="checkbox" checked={descriptive} onChange={event => setDescriptive(event.target.checked)} /><span>Allow descriptive observed claims<small>Supply availability assumptions per source. With strict selection the claim text is withheld.</small></span></label>
        {bindings.map((binding, index) => <fieldset className="research-context-binding" key={binding.id}>
          <legend>Source {index + 1}</legend>
          <div className="form-grid">
            <ContextField name="Retained news or speech"><select required value={binding.key} onChange={event => updateBinding(binding, { key: event.target.value, availability: "" })}>
              <option value="">Choose a retained source</option>{catalog.source_manifests.map(row => sourceOption(row, binding))}
            </select></ContextField>
            {descriptive && <ContextField name="Assumed availability" hint={`Leave blank to exclude unknown availability. ${stampHint}`}><input maxLength={40} value={binding.availability} onChange={event => updateBinding(binding, { availability: event.target.value })} /></ContextField>}
          </div>
          {bindings.length > 1 && <button type="button" className="text-button" onClick={() => setBindings(current => current.filter(item => item.id !== binding.id))}>Remove source {index + 1}</button>}
        </fieldset>)}
        <div className="research-context-actions">
          <button type="button" className="secondary-button" disabled={bindings.length >= Math.min(sourceLimit, catalog.source_manifests.length)} onClick={() => {
            const id = nextBinding.current++
            setBindings(current => [...current, { id, key: "", availability: "" }])
          }}>Add another source</button>
        </div>
        <p className="field-hint">Selected text is a dated external claim. Approval and historical eligibility are recorded with the sources.</p>
        {workflowMessage("select")}
        <div className="form-actions"><button type="submit" className="action-button" disabled={!catalog.source_manifests.length}>{pending === "select" ? "Publishing…" : "Publish context selection"}<ArrowRight size={16} aria-hidden="true" /></button></div>
      </fieldset></form>
    </details>

    {!reports.length && !catalog.source_manifests.length ? <p className="field-hint">No retained research context is loaded.</p> : <div className="table-wrap">
      <table className="data-table"><thead><tr><th>Retained artifact</th><th>Timing</th><th>Coverage and approval</th></tr></thead><tbody>
        {reports.map(row => <tr key={row.reference.key}>
          <td><strong>{row.label}</strong><small>{contextLabels[row.kind]}</small><details><summary>Artifact reference</summary><code className="source-id">{referenceText(row)}</code></details></td>
          <td><time dateTime={row.as_of}>{row.as_of}</time><small>{label(row.mode)}</small></td>
          <td>{row.kind === "macro_context" ? `${contextCount(row.observation_count, "observation")} · ${contextCount(row.excluded_source_count, "exclusion")} · ${row.unavailable_count} unavailable`
            : row.kind === "macro_bundle" ? `${contextCount(row.available_count, "component")} · ${row.unavailable_count} unavailable`
            : `${contextCount(row.selected_count, "claim")} · ${contextCount(row.excluded_source_count, "excluded source")}`}<small>{row.point_in_time_eligible ? "Historical eligibility verified" : "Historical eligibility unverified"}</small>
            {row.kind === "context_selection" && <details><summary>Source approval and exclusions</summary>
              <ul>{row.sources.map(source => <li key={source.manifest_ref.key}>
                <span className="source-id" title={source.manifest_ref.digest}>{source.kind} · {source.manifest_ref.digest.slice(0, 8)}</span>
                <small>Approval {label(source.approval_status)} · {contextCount(source.selected_count, "claim")} from {contextCount(source.item_count, "item")}</small>
                <small>{source.assumed_available_at ? `Assumed availability ${source.assumed_available_at}` : "Availability unknown"}</small>
                {[...source.exclusion_reasons.map(label), ...Object.entries(source.excluded_counts).map(([reason, count]) => `${label(reason)} · ${count}`), ...source.source_warnings.map(label)].map((detail, index) => <small key={index}>{detail}</small>)}
              </li>)}</ul>
            </details>}</td>
        </tr>)}
        {catalog.source_manifests.map(row => {
          const publication = row.source.declared_publication_at
          return <tr key={row.reference.key}>
            <td><strong>{row.label}</strong><small>{row.source.kind === "speech" ? "Speech transcript" : "News"}</small><details><summary>Source and artifact reference</summary><dl>
              <dt>Public origin</dt><dd className="source-id">{row.source.source_url}</dd>
              {row.source.speaker && <><dt>Speaker</dt><dd>{row.source.speaker}</dd></>}
              {row.source.channel && <><dt>Channel</dt><dd>{row.source.channel}</dd></>}
              <dt>Manifest</dt><dd className="source-id">{referenceText(row)}</dd>
              <dt>Source report</dt><dd className="source-id">{row.source_report_ref.digest}</dd>
              <dt>Original bytes</dt><dd className="source-id">{row.raw_capture_ref.digest}</dd>
            </dl></details></td>
            <td>{publication ? <time dateTime={publication}>{publication}</time> : "Publication unknown"}<small>Retrieved <time dateTime={row.retrieved_at}>{row.retrieved_at}</time></small></td>
            <td>{contextCount(row.item_count, "retained item")}<small>Approval {label(row.approval_status)} · historical eligibility {row.point_in_time_eligible ? "verified" : "unverified"}</small></td>
          </tr>
        })}
      </tbody></table>
    </div>}
  </section>
}
