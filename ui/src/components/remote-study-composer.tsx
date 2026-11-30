import { useCallback, useEffect, useRef, useState } from "react"
import { desktopError, getDesktopBridge, onDesktopReady, unwrapDesktop, type RemoteStudyOptions } from "@/lib/desktop"

type Props = {
  draft: string
  setDraft: (question: string) => void
  disabled: boolean
  onSubmit: (question: string, scopeId: string) => Promise<boolean>
}

export function RemoteStudyComposer({ draft, setDraft, disabled, onSubmit }: Props) {
  const [options, setOptions] = useState<RemoteStudyOptions | null>(null)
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
      if (!api?.get_remote_study_options || !api.run_remote_study) throw new Error("Open an updated HARNS desktop app to use remote research.")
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
  const ready = Boolean(options?.configured && scope && !loading && !disabled && started === null)
  const question = draft.trim()
  const oversized = new TextEncoder().encode(question).length > 2048

  async function submit() {
    if (!ready || !question || oversized || sending.current) return
    sending.current = true
    setSeconds(0)
    setStarted(Date.now())
    try {
      if (await onSubmit(question, scopeId)) setScopeId("")
    } finally {
      sending.current = false
      setStarted(null)
    }
  }

  return <form className="remote-study-form" onSubmit={event => { event.preventDefault(); void submit() }}>
    <div className="chat-toolbar">
      <label htmlFor="remote-study-scope">Study scope</label>
      <select id="remote-study-scope" value={scopeId} disabled={!options?.configured || !options.scopes.length || loading || disabled || started !== null} onChange={event => setScopeId(event.target.value)}>
        <option value="">Select a study and cutoff…</option>
        {options?.scopes.map(item => <option key={item.id} value={item.id}>{item.label} · {item.as_of}{item.descriptive ? " · descriptive" : " · strict"}</option>)}
      </select>
      <button type="button" disabled={loading || disabled || started !== null} onClick={() => void refresh()}>Refresh scopes</button>
      {options?.configured && options.model && <span className="chat-status">Model · {options.model}</span>}
    </div>
    <p className="remote-study-status" role="status">
      {loading ? "Loading authorized study scopes…" : error || (!options?.configured ? "Remote research is not configured. Configure the endpoint on this Mac and refresh." :
        !options.scopes.length ? "This workspace has no authorized study scopes. Load a study scope and refresh." :
        "Select the instruments and cutoff you authorize. The research result is saved in this conversation.")}
    </p>
    <div className="chat-composer">
      <textarea aria-label="Remote research question" placeholder="Ask a question about the selected study…" value={draft} disabled={disabled || started !== null} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void submit() }
      }} />
      <div className="chat-composer-actions">
        {started !== null
          ? <span role="status">Running remote study… <span aria-hidden="true">{seconds}s</span></span>
          : <small>{oversized ? "Shorten your question to 2,048 UTF-8 bytes." : "Enter to run · Shift+Enter for a new line"}</small>}
        <button type="submit" disabled={!ready || !question || oversized}>Run study</button>
      </div>
    </div>
  </form>
}
