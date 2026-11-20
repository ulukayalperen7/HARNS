import { useEffect, useRef, useState, type FormEvent } from "react"
import { ArrowRight, FileText } from "lucide-react"
import { desktopError, getDesktopBridge, unwrapDesktop, type DisclosureCatalog, type RetainedDisclosure, type Snapshot } from "@/lib/desktop"
import { disclosureArtifactReference, disclosureBundleDraft, disclosureId, disclosureInstant, disclosureLimit, disclosurePeerLimit, disclosurePriceMatches, maxDisclosureUploadBytes, parseDisclosureJson, type DisclosureDraft, type DisclosurePriceRole } from "@/lib/disclosure-study"

function priceLabel(snapshot: Snapshot): string {
  return `${snapshot.symbol} · ${snapshot.start} – ${snapshot.end_exclusive} exclusive · ${snapshot.snapshot_id.slice(0, 8)}${snapshot.price_unit == null ? " · unit unavailable" : ""}`
}

function encodeDisclosureFile(file: File): Promise<string> {
  if (!/\.html?$/i.test(file.name) || !file.size || file.size > maxDisclosureUploadBytes) throw new Error("Choose a local HTML file between one byte and 10 MiB.")
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onerror = () => reject(new Error("The local HTML file could not be read."))
    reader.onload = () => {
      const payload = typeof reader.result === "string" ? reader.result.split(",", 2)[1] : null
      if (payload) resolve(payload)
      else reject(new Error("The local HTML file could not be read."))
    }
    reader.readAsDataURL(file)
  })
}

export function DisclosureStudy({ snapshots, draft, connected, disabled, pending, error, onChange, onSubmit, onOpenSources }: {
  snapshots: Snapshot[]
  draft: DisclosureDraft
  connected: boolean
  disabled: boolean
  pending: boolean
  error: string
  onChange: (update: (draft: DisclosureDraft) => DisclosureDraft) => void
  onSubmit: (event: FormEvent) => void
  onOpenSources: () => void
}) {
  const [catalog, setCatalog] = useState<DisclosureCatalog | null>(null)
  const [catalogVersion, refreshCatalog] = useState(0)
  const [catalogError, setCatalogError] = useState("")
  const [working, setWorking] = useState(false)
  const [inputError, setInputError] = useState("")
  const [savedReference, setSavedReference] = useState("")
  const [htmlFile, setHtmlFile] = useState<File | null>(null)
  const [kapId, setKapId] = useState("")
  const [attachment, setAttachment] = useState({ filing: "", issuer: "", availability: "", manifest: "" })
  const upload = useRef<HTMLInputElement>(null)
  const { stock, index, peers, filings, issuerEvidence, asOf, descriptive, assumptions, compareIssuerPeriods } = draft
  const selectedIds = [stock, index, ...peers]
  const knownFilings = filings.filter(item => item.disclosure_id !== undefined)
  const priceChoices = (role: DisclosurePriceRole, selected: string) => {
    const other = snapshots.filter(item => item.snapshot_id !== selected && selectedIds.includes(item.snapshot_id))
    return snapshots.filter(item => disclosurePriceMatches(item, role) && !other.some(pinned => pinned.symbol === item.symbol || pinned.snapshot_id === item.snapshot_id))
  }
  const peerChoices = priceChoices("peer", "")
  const selectedIssuer = filings.find(item => item.issuer_ref)?.issuer_ref
  const filingChoices = catalog?.records.filter(item => (!selectedIssuer || item.issuer_ref === selectedIssuer) && !filings.some(filing => filing.ref.key === item.ref.key || filing.disclosure_id === item.disclosure_id)) ?? []
  const availableBindings = knownFilings.filter(filing => !issuerEvidence.some(item => item.disclosure_id === filing.disclosure_id))
  const edit = (changes: Partial<DisclosureDraft>) => {
    setInputError("")
    const sourceChanged = "stock" in changes || "index" in changes || "peers" in changes || "filings" in changes
    onChange(current => ({ ...current, ...changes, descriptive: sourceChanged ? false : changes.descriptive ?? current.descriptive }))
  }

  useEffect(() => {
    if (!connected) return
    const api = getDesktopBridge()
    if (!api?.get_disclosure_catalog) return
    let current = true
    void unwrapDesktop(api.get_disclosure_catalog()).then(value => {
      if (current) { setCatalog(value); setCatalogError("") }
    }).catch(failure => {
      if (current) setCatalogError(desktopError(failure))
    })
    return () => { current = false }
  }, [connected, catalogVersion])

  function addFiling(record: RetainedDisclosure) {
    if (filings.length >= disclosureLimit) throw new Error("A disclosure study can contain up to 64 filings.")
    if (filings.some(item => item.ref.key === record.ref.key || item.disclosure_id === record.disclosure_id)) throw new Error("This KAP disclosure is already selected.")
    if (selectedIssuer && record.issuer_ref !== selectedIssuer) throw new Error("Select disclosures for one KAP issuer.")
    onChange(current => ({ ...current, filings: [...current.filings, record], descriptive: false }))
  }

  async function saveInput(action: () => Promise<void>) {
    setWorking(true); setInputError("")
    try { await action() }
    catch (failure) { setInputError(desktopError(failure)) }
    finally { setWorking(false) }
  }

  async function addReference() {
    await saveInput(async () => {
      const api = getDesktopBridge()
      if (!api?.verify_disclosure_input) throw new Error("The desktop disclosure verifier is unavailable.")
      const document = parseDisclosureJson(savedReference)
      const ref = disclosureArtifactReference(Object.hasOwn(document, "evidence") ? document.evidence : document)
      const record = await unwrapDesktop(api.verify_disclosure_input({ ref }))
      if (record.ref.key !== ref.key || record.ref.digest !== ref.digest || record.ref.size !== ref.size) throw new Error("The verified reference differs from the supplied artifact.")
      addFiling(record)
      setSavedReference("")
      refreshCatalog(value => value + 1)
    })
  }

  async function importHtml() {
    await saveInput(async () => {
      const api = getDesktopBridge()
      if (!api?.import_disclosure_input || !htmlFile) throw new Error("Choose a rendered KAP HTML file in the native app.")
      const disclosure_id = disclosureId(kapId.trim())
      if (filings.some(item => item.disclosure_id === disclosure_id)) throw new Error("This KAP disclosure is already selected.")
      const content_base64 = await encodeDisclosureFile(htmlFile)
      const record = await unwrapDesktop(api.import_disclosure_input({ disclosure_id, content_base64 }))
      if (record.disclosure_id !== disclosure_id) throw new Error("The imported disclosure ID differs from the selected ID.")
      addFiling(record)
      setHtmlFile(null); setKapId("")
      if (upload.current) upload.current.value = ""
      refreshCatalog(value => value + 1)
    })
  }

  async function bindIssuerEvidence() {
    await saveInput(async () => {
      const disclosure_id = disclosureId(attachment.filing.trim())
      const issuer_ref = attachment.issuer.trim()
      if (!issuer_ref || issuerEvidence.some(item => item.issuer_ref !== issuer_ref)) throw new Error("Enter one consistent issuer reference from the transcribed observations.")
      if (issuerEvidence.some(item => item.disclosure_id === disclosure_id) || (knownFilings.length === filings.length && !availableBindings.some(item => item.disclosure_id === disclosure_id))) throw new Error("Choose a selected disclosure that has no issuer attachment.")
      const assumed_available_at = disclosureInstant(attachment.availability, "Assumed issuer evidence availability")
      const document = parseDisclosureJson(attachment.manifest)
      let manifest
      if (Object.hasOwn(document, "key")) manifest = disclosureArtifactReference(document)
      else {
        const api = getDesktopBridge()
        if (!api?.retain_issuer_manifest) throw new Error("Paste the exact retained issuer-manifest reference with its key, digest and size.")
        manifest = (await unwrapDesktop(api.retain_issuer_manifest({ manifest: document }))).ref
      }
      onChange(current => ({ ...current, issuerEvidence: [...current.issuerEvidence, { disclosure_id, issuer_ref, assumed_available_at, manifest }] }))
      setAttachment(current => ({ ...current, filing: "", availability: "", manifest: "" }))
    })
  }

  return <section className="surface disclosure-study" aria-labelledby="disclosure-study-title">
    <div className="section-heading"><div><h2 id="disclosure-study-title">Quarterly disclosure reaction</h2><p>1, 5 and 20 scheduled session returns. Compare the stock with a retained index and sector peer median.</p></div><FileText size={22} aria-hidden="true" /></div>
    <form onSubmit={onSubmit}><fieldset disabled={disabled || working}>
      {Boolean(catalog?.bundles.length) && <label className="field"><span>Load inputs from a retained run (optional)</span><select value="" onChange={event => {
        const bundle = catalog?.bundles.find(item => item.run_id === event.target.value)
        if (bundle) { setInputError(""); onChange(() => disclosureBundleDraft(bundle.request, catalog?.records ?? [])) }
      }}><option value="">Select retained inputs</option>{catalog?.bundles.map(bundle => <option key={bundle.run_id} value={bundle.run_id}>{bundle.label} · {bundle.run_id.slice(0, 8)}</option>)}</select><small>Loads pinned inputs for a new calculation in strict mode.</small></label>}

      <fieldset className="disclosure-study-section"><legend>Price snapshots</legend>
        <div className="form-grid">{([{ field: "stock", label: "Stock snapshot" }, { field: "index", label: "Index snapshot" }] as const).map(({ field, label }) => <label className="field" key={field}><span>{label}</span><select required value={draft[field]} onChange={event => edit({ [field]: event.target.value })}><option value="">Select an accepted snapshot</option>{draft[field] && !snapshots.some(item => item.snapshot_id === draft[field]) && <option value={draft[field]}>Pinned snapshot · {draft[field]}</option>}{priceChoices(field, draft[field]).map(item => <option key={item.snapshot_id} value={item.snapshot_id}>{priceLabel(item)}</option>)}</select>{draft[field] && <code className="source-id">{draft[field]}</code>}</label>)}</div>
        <label className="field"><span>Add a sector peer snapshot</span><select value="" disabled={peers.length >= disclosurePeerLimit || !peerChoices.length} onChange={event => { if (event.target.value) edit({ peers: [...peers, event.target.value] }) }}><option value="">Select an accepted snapshot</option>{peerChoices.map(item => <option key={item.snapshot_id} value={item.snapshot_id}>{priceLabel(item)}</option>)}</select><small>Select two to six peers distinct from the stock and index. The application preserves this order.</small></label>
        {(!snapshots.some(item => disclosurePriceMatches(item, "index")) || new Set(snapshots.filter(item => disclosurePriceMatches(item, "stock")).map(item => item.symbol)).size < 3) && !(stock && index && peers.length >= 2) && <p className="field-hint">Add retained price data for the three roles. <button className="text-button" type="button" onClick={onOpenSources}>Open Sources</button></p>}
        {peers.length > 0 && <ul className="disclosure-sources" aria-label="Pinned sector peers">{peers.map(id => {
          const source = snapshots.find(item => item.snapshot_id === id)
          return <li key={id}><div><strong>{source ? priceLabel(source) : "Pinned snapshot"}</strong><code className="source-id">{id}</code></div><button type="button" className="text-button" aria-label={`Remove peer ${source?.symbol ?? id}`} onClick={() => edit({ peers: peers.filter(item => item !== id) })}>Remove</button></li>
        })}</ul>}
      </fieldset>

      <fieldset className="disclosure-study-section"><legend>KAP disclosure evidence</legend>
        <label className="field"><span>Add a retained disclosure</span><select value="" disabled={!filingChoices.length || filings.length >= disclosureLimit} onChange={event => {
          const item = filingChoices.find(record => record.ref.key === event.target.value)
          if (item) { setInputError(""); addFiling(item) }
        }}><option value="">Select a verified retained record</option>{filingChoices.map(record => <option key={record.ref.key} value={record.ref.key}>#{record.disclosure_id} · {record.title}{record.reported_local_time ? ` · ${record.reported_local_time}` : ""}</option>)}</select><small>Select filings for one issuer. A displayed local KAP clock requires a timezone assumption for descriptive analysis.</small></label>
        {catalogError && <p className="inline-error" role="status">Disclosure records could not load. {catalogError} <button className="text-button" type="button" onClick={() => refreshCatalog(value => value + 1)}>Retry catalog</button></p>}
        {catalog && !catalog.records.length && <p className="field-hint">No verified filings are listed. Import local HTML or add a retained reference below.</p>}
        {catalog?.truncated && <p className="field-hint">The catalog is bounded. Use an exact retained reference to add a filing outside this list.</p>}
        {!!filings.length && <ul className="disclosure-sources" aria-label="Pinned KAP disclosures">{filings.map(filing => <li key={filing.ref.key}>
          <div><strong>{filing.disclosure_id ? `#${filing.disclosure_id} · ${filing.title ?? "KAP filing"}` : "Retained KAP filing"}</strong>{filing.issuer_ref && <small>{filing.issuer_ref}</small>}<small>{filing.published_at ? `Published ${filing.published_at}` : filing.reported_local_time ? `Reported local clock ${filing.reported_local_time} · publication unverified` : "Publication time unverified"}</small><code className="source-id">{filing.ref.key} · {filing.ref.size} bytes</code></div>
          <button type="button" className="text-button" aria-label={`Remove filing ${filing.disclosure_id ?? filing.ref.key}`} onClick={() => {
            const issuerEvidence = draft.issuerEvidence.filter(item => item.disclosure_id !== filing.disclosure_id)
            edit({ filings: filings.filter(item => item.ref.key !== filing.ref.key), issuerEvidence, compareIssuerPeriods: issuerEvidence.length > 0 && compareIssuerPeriods })
          }}>Remove</button>
        </li>)}</ul>}
        <details><summary>Import local KAP HTML or add a retained reference</summary><p className="field-hint">Save the rendered financial disclosure HTML and enter its KAP ID. The local importer verifies the filing against its ID and preserves the capture.</p>
          <div className="form-grid"><label className="field"><span>KAP disclosure ID</span><input inputMode="numeric" maxLength={16} value={kapId} onChange={event => setKapId(event.target.value)} /></label><label className="field"><span>Rendered KAP HTML file</span><input type="file" accept=".html,.htm,text/html" ref={upload} onChange={event => setHtmlFile(event.target.files?.[0] ?? null)} /><small>Maximum 10 MiB.</small></label></div>
          <div className="form-actions"><button className="secondary-button" type="button" disabled={!htmlFile || !kapId || filings.length >= disclosureLimit} onClick={() => void importHtml()}>Import and select filing</button></div>
          <label className="field"><span>KAP import JSON or evidence reference</span><textarea rows={3} maxLength={65536} value={savedReference} onChange={event => setSavedReference(event.target.value)} /><small>Paste the import result or its evidence object with key, digest and size. Its bytes must exist in this workspace.</small></label>
          <div className="form-actions"><button className="secondary-button" type="button" disabled={!savedReference.trim() || filings.length >= disclosureLimit} onClick={() => void addReference()}>Add retained reference</button></div>
        </details>
      </fieldset>

      <fieldset className="disclosure-study-section"><legend>Issuer measurements (optional)</legend>
        <p className="field-hint">Attachments preserve source-defined observations and assumed availability. Period comparisons require compatible standalone-quarter definitions, units and inflation basis.</p>
        {!!issuerEvidence.length && <ul className="disclosure-sources" aria-label="Pinned issuer attachments">{issuerEvidence.map(item => <li key={item.disclosure_id}>
          <div><strong>#{item.disclosure_id} · {item.issuer_ref}</strong><small>Assumed availability {item.assumed_available_at}</small><code className="source-id">{item.manifest.key} · {item.manifest.size} bytes</code></div><button type="button" className="text-button" aria-label={`Remove issuer attachment for ${item.disclosure_id}`} onClick={() => edit({ issuerEvidence: issuerEvidence.filter(binding => binding.disclosure_id !== item.disclosure_id), compareIssuerPeriods: issuerEvidence.length > 1 && compareIssuerPeriods })}>Remove</button>
        </li>)}</ul>}
        <details><summary>Attach a retained issuer manifest</summary><fieldset disabled={issuerEvidence.length >= filings.length}>
          <div className="form-grid"><label className="field"><span>Filing for issuer attachment</span>{knownFilings.length === filings.length ? <select value={attachment.filing} onChange={event => setAttachment(current => ({ ...current, filing: event.target.value }))}><option value="">Select a pinned filing</option>{availableBindings.map(item => <option key={item.ref.key} value={item.disclosure_id}>#{item.disclosure_id} · {item.title}</option>)}</select> : <input inputMode="numeric" maxLength={16} value={attachment.filing} onChange={event => setAttachment(current => ({ ...current, filing: event.target.value }))} />}</label>
          <label className="field"><span>Issuer reference in transcription</span><input maxLength={256} value={attachment.issuer} placeholder="issuer:example" onChange={event => setAttachment(current => ({ ...current, issuer: event.target.value }))} /></label></div>
          <label className="field"><span>Assumed issuer evidence availability</span><input maxLength={32} placeholder="2026-08-05T09:00:00+03:00" value={attachment.availability} onChange={event => setAttachment(current => ({ ...current, availability: event.target.value }))} /><small>Include seconds and an explicit UTC offset or Z.</small></label>
          <label className="field"><span>Issuer manifest import JSON or reference</span><textarea rows={3} maxLength={65536} value={attachment.manifest} onChange={event => setAttachment(current => ({ ...current, manifest: event.target.value }))} /></label>
          <div className="form-actions"><button className="secondary-button" type="button" disabled={!attachment.filing || !attachment.issuer.trim() || !attachment.availability.trim() || !attachment.manifest.trim()} onClick={() => void bindIssuerEvidence()}>Add issuer attachment</button></div>
        </fieldset></details>
        <label className="consent-field"><input type="checkbox" disabled={!issuerEvidence.length} checked={compareIssuerPeriods} onChange={event => edit({ compareIssuerPeriods: event.target.checked })} /><span>Check compatible prior-year issuer periods<small>Unavailable or incompatible observations retain their exclusion reasons.</small></span></label>
      </fieldset>

      <fieldset className="disclosure-study-section"><legend>Analysis clock</legend>
        <label className="field"><span>Analysis cutoff timestamp</span><input required maxLength={32} value={asOf} placeholder="2026-09-10T23:59:59+03:00" onChange={event => edit({ asOf: event.target.value })} /><small>Include seconds and an explicit UTC offset or Z. The cutoff applies to available filing evidence and close prices.</small></label>
        <label className="consent-field"><input type="checkbox" checked={descriptive} onChange={event => edit({ descriptive: event.target.checked })} /><span>Allow descriptive analysis<small>Strict mode requires verified historical availability and session closes. Descriptive mode records the clock assumptions and source limitations.</small></span></label>
        {descriptive && <div className="form-grid"><label className="field"><span>Assumed filing timezone</span><input required maxLength={64} placeholder="Europe/Istanbul" value={assumptions.publication_timezone} onChange={event => edit({ assumptions: { ...assumptions, publication_timezone: event.target.value } })} /></label><label className="field"><span>Assumed full-day close</span><input required type="time" step="1" value={assumptions.full_close} onChange={event => edit({ assumptions: { ...assumptions, full_close: event.target.value } })} /></label><label className="field"><span>Assumed half-day close</span><input required type="time" step="1" value={assumptions.half_close} onChange={event => edit({ assumptions: { ...assumptions, half_close: event.target.value } })} /></label></div>}
        <p className="field-hint">Scheduled-session windows can be incomplete at the cutoff or because prices are missing. The study reports descriptive return differences and leaves causal claims unassessed.</p>
      </fieldset>
      {working && <p className="field-hint" role="status">Validating retained evidence…</p>}
      {(inputError || error) && <p className="inline-error" role="alert">{inputError || error}</p>}
      <div className="form-actions"><button className="action-button" type="submit" disabled={!stock || !index || peers.length < 2 || !filings.length}>{pending ? "Running…" : "Run disclosure reaction"}<ArrowRight size={16} aria-hidden="true" /></button></div>
    </fieldset></form>
  </section>
}
