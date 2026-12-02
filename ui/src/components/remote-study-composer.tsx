import { useCallback, useEffect, useRef, useState } from "react"
import { desktopError, getDesktopBridge, onDesktopReady, unwrapDesktop, type RemoteStudyOptions } from "@/lib/desktop"

type Props = {
  draft: string
  setDraft: (question: string) => void
  disabled: boolean
  scopedOnly: boolean
  onSubmit: (question: string, scopeId: string) => Promise<boolean>
}

export function RemoteStudyComposer({ draft, setDraft, disabled, scopedOnly, onSubmit }: Props) {
  const [options, setOptions] = useState<RemoteStudyOptions | null>(null)
  const [studySelected, setStudySelected] = useState(false)
  const choosingStudy = scopedOnly || studySelected
  const [scopeId, setScopeId] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [started, setStarted] = useState<number | null>(null)
  const [seconds, setSeconds] = useState(0)
  const sending = useRef(false)
  const generation = useRef(0)

  const refresh = useCallback(async () => {
    const current = ++generation.current
    setLoading(true)
    setError("")
    setScopeId("")
    setOptions(null)
    try {
      const api = getDesktopBridge()
      if (!api?.get_remote_study_options || !api.run_remote_study || !api.run_remote_chat) throw new Error("Open an updated HARNS desktop app to use verified studies.")
      const result = await unwrapDesktop(api.get_remote_study_options({}))
      if (current === generation.current) setOptions(result)
    } catch (failure) {
      if (current === generation.current) setError(desktopError(failure))
    } finally {
      if (current === generation.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    const load = () => { if (active && !sending.current) void refresh() }
    void Promise.resolve().then(load)
    const unsubscribe = onDesktopReady(load)
    return () => { active = false; unsubscribe() }
  }, [refresh])

  useEffect(() => {
    if (started === null) return
    const timer = window.setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [started])

  const scope = options?.scopes.find(item => item.id === scopeId)
  const ready = Boolean(options?.configured && (!choosingStudy || scope) && !loading && !disabled && started === null)
  const question = draft.trim()
  const oversized = new TextEncoder().encode(question).length > 2048

  async function submit() {
    if (!ready || !question || oversized || sending.current) return
    sending.current = true
    setSeconds(0)
    setStarted(Date.now())
    try {
      if (await onSubmit(question, scopeId)) { setScopeId(""); setStudySelected(false) }
    } finally {
      sending.current = false
      setStarted(null)
    }
  }

  return <form className="remote-study-form" onSubmit={event => { event.preventDefault(); void submit() }}>
    {(loading || error || !options?.configured) && <p className="remote-study-status" role="status">
      {loading ? "Checking study model…" : error || "Set up the local study model or configure a remote endpoint."}
      {!loading && <button type="button" className="text-button" onClick={() => void refresh()}>Refresh</button>}
    </p>}
    {choosingStudy && <div className="chat-toolbar">
      <label htmlFor="remote-study-scope">Study scope</label>
      <select id="remote-study-scope" value={scopeId} disabled={!options?.configured || !options.scopes.length || loading || disabled || started !== null} onChange={event => setScopeId(event.target.value)}>
        <option value="">Select a study and cutoff…</option>
        {options?.scopes.map(item => <option key={item.id} value={item.id}>{item.label} · {item.as_of}{item.descriptive ? " · descriptive" : " · strict"}</option>)}
      </select>
      <button type="button" disabled={loading || disabled || started !== null} onClick={() => void refresh()}>Refresh scopes</button>
      {options?.configured && !options.scopes.length && <span className="chat-status">No study scopes are available in this workspace.</span>}
    </div>}
    <div className="chat-composer">
      <textarea aria-label="Message HARNS" placeholder={choosingStudy ? "Ask a question about the selected study…" : "Ask a question or follow up on the last answer…"} value={draft} disabled={disabled || started !== null} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void submit() }
      }} />
      <div className="chat-composer-actions">
        {!scopedOnly && <button type="button" className="text-button" aria-expanded={choosingStudy} disabled={loading || disabled || started !== null || !options?.configured} onClick={() => {
          setScopeId("")
          setStudySelected(!studySelected)
        }}>{choosingStudy ? "Return to chat" : "Run a verified study"}</button>}
        {started !== null
          ? <span role="status">{choosingStudy ? "Running study…" : "Responding…"} <span aria-hidden="true">{seconds}s</span></span>
          : <small>{oversized ? "Shorten your question to 2,048 UTF-8 bytes." : ""}</small>}
        <button type="submit" disabled={!ready || !question || oversized}>{choosingStudy ? "Run study" : "Send"}</button>
      </div>
    </div>
  </form>
}
