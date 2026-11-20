import { useEffect, useRef, useState } from "react"
import Markdown from "react-markdown"
import remarkGfm from "remark-gfm"
import { markdownComponents } from "@/lib/markdown"
import { applyChatStreamEvents, createChatStreamState, desktopError, getDesktopBridge, onDesktopReady, unwrapDesktop, type ChatStreamState, type DesktopBridge, type ChatStudyScope, type StudyOperationView } from "@/lib/desktop"
import { boundedReceipts, canOriginateStudy, citedRunIds, completeResearchTurn, contextSummary, createStudyHandoff, freezeContext, hasTurnContext, latestTurnId, requestContext, shortId, visibleStudyResults, type ResearchChatMessage, type SnapshotEvidence, type ToolReceipt } from "@/lib/chat-evidence"
import type { ResearchChatProps, StudyKind, SubmittedChatContext } from "@/lib/research-workspace"
import { ChatContextChips } from "@/components/chat-context-chips"
import { ChatStudyResults } from "@/components/chat-study-results"
import { captureStudyScope, operationMatchesScope, retainChatOperation, type ChatStudyDraft } from "@/lib/chat-studies"
import { ChatAnalysisSettings } from "@/components/chat-analysis-settings"
import { ChatStudyOperations } from "@/components/chat-study-operations"

type Runtime = "mlx" | "ollama"
type StreamSession = { id: string; generation: number; started: boolean; cancelRequested: boolean; cancelSent: boolean; bridge: DesktopBridge }
type ActiveTurn = { prompt: string; turnId: string; context: SubmittedChatContext; stream: ChatStreamState }

export function ChatPanel({ selectedEvidence, onRemoveEvidence, onOpenRun, onDiscussResult, onStartStudy, studyResults }: ResearchChatProps) {
  const [runtime, setRuntime] = useState<Runtime>("mlx")
  const [models, setModels] = useState<string[]>([])
  const [model, setModel] = useState("")
  const [connected, setConnected] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [pending, setPending] = useState(false)
  const [messages, setMessages] = useState<ResearchChatMessage[]>([])
  const [turn, setTurn] = useState<ActiveTurn | null>(null)
  const [stopping, setStopping] = useState(false)
  const [draft, setDraft] = useState("")
  const [error, setError] = useState("")
  const [analysis, setAnalysis] = useState<ChatStudyDraft>({ enabled: false, kind: "weekday", start: "", split: "", as_of: "", descriptive: false, per_side_cost_bps: "" })
  const [operations, setOperations] = useState<StudyOperationView[]>([])
  const [operationBusy, setOperationBusy] = useState<string | null>(null)
  const operationScopes = useRef(new Map<string, ChatStudyScope>())
  const operationWorking = useRef(false)
  const [conversationId, setConversationId] = useState(() => crypto.randomUUID())
  const scrollEnd = useRef<HTMLDivElement>(null)
  const generation = useRef(0)
  const streamGeneration = useRef(0)
  const session = useRef<StreamSession | null>(null)
  const mounted = useRef(false)

  async function connect(selected: Runtime) {
    if (session.current) return
    const current = ++generation.current
    setConnecting(true)
    setConnected(false)
    setModels([])
    setModel("")
    setError("")
    try {
      const bridge = getDesktopBridge()
      if (!bridge) throw new Error("Open the HARNS desktop app to connect to a local model.")
      const status = await unwrapDesktop(bridge.get_chat_status({ runtime: selected }))
      if (!mounted.current || current !== generation.current) return
      setConnected(status.connected)
      setModels(status.models)
      setModel(status.models[0] ?? "")
      if (status.error) setError(status.error)
    } catch (failure) {
      if (mounted.current && current === generation.current) setError(desktopError(failure))
    } finally {
      if (mounted.current && current === generation.current) setConnecting(false)
    }
  }

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      const current = session.current
      session.current = null
      if (current) void current.bridge.cancel_chat_stream({ stream_id: current.id }).catch(() => {})
    }
  }, [])
  useEffect(() => {
    let active = true
    void Promise.resolve().then(() => { if (active) void connect(runtime) })
    const unsubscribe = onDesktopReady(() => { if (active) void connect(runtime) })
    return () => { active = false; unsubscribe() }
  }, [runtime])
  useEffect(() => { scrollEnd.current?.scrollIntoView({ behavior: "smooth" }) }, [messages, pending, turn, studyResults])

  async function requestStop(current: StreamSession) {
    current.cancelRequested = true
    setStopping(true)
    setTurn(value => value?.stream.streamId === current.id ? { ...value, stream: { ...value.stream, cancelRequested: true } } : value)
    if (!current.started || current.cancelSent) return
    current.cancelSent = true
    try {
      await unwrapDesktop(current.bridge.cancel_chat_stream({ stream_id: current.id }))
    } catch (failure) {
      if (mounted.current && session.current === current) {
        current.cancelSent = false
        setStopping(false)
        setError(`Stop failed: ${desktopError(failure)} Retry Stop or wait for the stream to finish.`)
      }
    }
  }

  async function send() {
    const content = draft.trim()
    if (!content || !model || !connected || pending || session.current || operationWorking.current) return
    const conversation = [...messages, { role: "user" as const, content }]
    if (conversation.length > 24 || new TextEncoder().encode(conversation.map(item => item.content).join("")).length > 65536) {
      setError("Conversation limit reached. Start a new conversation to continue.")
      return
    }
    const bridge = getDesktopBridge()
    if (!bridge) { setError("The desktop connection is unavailable."); return }
    const frozenContext = freezeContext(selectedEvidence)
    const turnId = crypto.randomUUID()
    let study: ChatStudyScope | undefined
    try { study = captureStudyScope(analysis, selectedEvidence, { conversation_id: conversationId, turn_id: turnId }) }
    catch (failure) { setError(desktopError(failure)); return }
    if (study) setAnalysis(value => ({ ...value, enabled: false }))
    const current: StreamSession = { id: crypto.randomUUID(), generation: ++streamGeneration.current, started: false, cancelRequested: false, cancelSent: false, bridge }
    session.current = current
    let stream = createChatStreamState(current.id)
    const isCurrent = () => mounted.current && session.current === current && streamGeneration.current === current.generation
    const updateTurn = () => { if (isCurrent()) setTurn({ prompt: content, turnId, context: frozenContext, stream }) }
    setDraft(""); setPending(true); setStopping(false); setError(""); updateTurn()
    try {
      const requestContextPayload = requestContext(frozenContext)
      await unwrapDesktop(bridge.start_chat_stream({ stream_id: current.id, request: { runtime, model, ...(study ? { study } : {}), messages: conversation.map(({ role, content }) => ({ role, content })), ...(requestContextPayload ? { context: requestContextPayload } : {}) } }))
      current.started = true
      if (!isCurrent()) { void bridge.cancel_chat_stream({ stream_id: current.id }).catch(() => {}); return }
      if (current.cancelRequested) await requestStop(current)
      while (isCurrent()) {
        const response = await unwrapDesktop(bridge.read_chat_stream({ stream_id: current.id }))
        if (!isCurrent()) return
        stream = applyChatStreamEvents({ ...stream, cancelRequested: current.cancelRequested }, current.id, response.events, response.operations)
        if (study) {
          for (const view of stream.operations) {
            if (!operationMatchesScope(view, study)) throw new Error("Study receipt does not match this message. Check History for its authoritative status.")
            operationScopes.current.set(view.operation.operation_id, study)
            setOperations(current => retainChatOperation(current, view))
          }
        }
        updateTurn()
        if (stream.status !== "active") {
          if (stream.status === "done") { setMessages(completeResearchTurn(messages, content, stream, { conversationId, turnId, context: frozenContext })); setTurn(null) }
          else { setDraft(content); if (stream.status === "failed") setError(`Response failed: ${stream.error}`); else setError("") }
          break
        }
        if (!response.active) throw new Error("The response ended without a completed result. Retry your message.")
        await new Promise(resolve => setTimeout(resolve, 100))
      }
    } catch (failure) {
      void bridge.cancel_chat_stream({ stream_id: current.id }).catch(() => {})
      if (isCurrent()) {
        stream = { ...stream, status: "failed", error: desktopError(failure), result: null }
        updateTurn(); setDraft(content); setError(`Response failed: ${stream.error}`)
      }
    } finally {
      if (isCurrent()) { session.current = null; setPending(false); setStopping(false) }
    }
  }

  async function reconcileOperation(view: StudyOperationView, execute: boolean) {
    if (operationWorking.current || session.current) return
    const bridge = getDesktopBridge()
    const scope = operationScopes.current.get(view.operation.operation_id)
    if (!bridge || !scope) return
    operationWorking.current = true; setOperationBusy(view.operation.operation_id); setError("")
    try {
      const next = await unwrapDesktop(execute ? bridge.execute_study_operation({ operation_id: view.operation.operation_id }) : bridge.get_study_operation({ operation_id: view.operation.operation_id }))
      if (next.operation.operation_id !== view.operation.operation_id || next.operation.attempt_id !== view.operation.attempt_id || next.operation.submission_id !== view.operation.submission_id || !operationMatchesScope(next, scope)) throw new Error("Operation receipt changed identity. Preserve this operation and check History.")
      if (mounted.current) setOperations(current => retainChatOperation(current, next))
    } catch (failure) { if (mounted.current) setError(`Study outcome is unknown. Check the same operation in History. ${desktopError(failure)}`) }
    finally { operationWorking.current = false; if (mounted.current) setOperationBusy(null) }
  }

  function startStudy(kind: StudyKind, evidence: SnapshotEvidence) {
    if (!canOriginateStudy(evidence)) return
    onStartStudy(createStudyHandoff(conversationId, turn?.turnId ?? latestTurnId(messages) ?? crypto.randomUUID(), kind, evidence.snapshot))
  }

  async function startLocalModel() {
    if (session.current) return
    setConnecting(true)
    setError("")
    try {
      const bridge = getDesktopBridge()
      if (!bridge) throw new Error("Open the HARNS desktop app to start the local model.")
      await unwrapDesktop(bridge.start_local_model())
      await connect("mlx")
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setConnecting(false)
    }
  }

  const currentResults = visibleStudyResults(studyResults, conversationId)
  const currentOperations = operations.filter(view => view.operation.origin?.conversation_id === conversationId)

  return <section className="chat-panel" aria-label="Local model conversation">
    <div className="chat-toolbar">
      <select aria-label="Local runtime" value={runtime} disabled={pending || connecting} onChange={event => setRuntime(event.target.value as Runtime)}>
        <option value="mlx">MLX</option><option value="ollama">Ollama</option>
      </select>
      <select aria-label="Local model" value={model} disabled={pending || connecting || !models.length} onChange={event => setModel(event.target.value)}>
        {!models.length && <option value="">No model available</option>}
        {models.map(name => <option key={name} value={name}>{name.split("/").filter(Boolean).at(-1)?.replace(/-[a-f0-9]{40}$/, "") ?? name}</option>)}
      </select>
      <button type="button" disabled={connecting || pending} onClick={() => void connect(runtime)}>{connecting ? "Connecting…" : "Connect"}</button>
      {runtime === "mlx" && !connected && <button type="button" disabled={connecting || pending} onClick={() => void startLocalModel()}>Start local model</button>}
      <span className="chat-status" role="status">{connected ? "Local model" : "Offline"}</span>
      <button type="button" disabled={pending || operationBusy !== null || (!messages.length && !turn && !currentResults.length && !currentOperations.length)} onClick={() => { ++streamGeneration.current; setMessages([]); setTurn(null); setError(""); setConversationId(crypto.randomUUID()); setAnalysis(value => ({ ...value, enabled: false })) }}>New chat</button>
    </div>
    <div className="chat-messages" aria-live="polite" aria-busy={pending}>
      {!messages.length && !turn && !currentResults.length && !currentOperations.length && <div className="chat-empty"><h2>Talk to HARNS</h2><p>Ask about your workspace, inspect retained research, or explore a question.</p>
        {!connected && <p>{runtime === "mlx" ? "Start your installed local model to begin." : "Start Ollama on 127.0.0.1:11434, then connect."}</p>}
      </div>}
      {messages.map((message, index) => {
        const citations = message.role === "assistant" ? citedRunIds(message.runs) : []
        const turnContext = message.role === "assistant" && hasTurnContext(message.context) ? message.context : null
        const receipts: ToolReceipt[] = message.role === "assistant" && message.receipts?.length ? message.receipts : []
        return <article key={index} className={`chat-message is-${message.role}`}>
          <strong>{message.role === "user" ? "You" : "HARNS · Unverified"}</strong>
          <div className="chat-message-content">{message.role === "assistant" ? <Markdown components={markdownComponents} skipHtml disallowedElements={["img"]} remarkPlugins={[remarkGfm]}>{message.content}</Markdown> : message.content}</div>
          {turnContext && <small className="chat-status" title={[...turnContext.snapshot_ids, ...turnContext.run_ids].join(", ")}>Turn context: {contextSummary(turnContext)}</small>}
          {!!citations.length && <div className="chat-citations">{citations.map(runId => <button key={runId} type="button" className="text-button" title={`Run ${runId}`} aria-label={`Open report for run ${runId}`} onClick={() => onOpenRun(runId)}>Open report · {shortId(runId)}</button>)}</div>}
          {!!receipts.length && <details className="chat-receipts"><summary>{receipts.length} tool {receipts.length === 1 ? "receipt" : "receipts"}</summary><ol>{boundedReceipts(receipts).map((receipt, receiptIndex) => <li key={receiptIndex}><strong>{receipt.name}</strong><dl><dt>Arguments</dt><dd><code>{receipt.arguments}</code></dd><dt>Result</dt><dd><code>{receipt.result}</code></dd></dl></li>)}</ol></details>}
        </article>
      })}
      {turn && <>
        <article className="chat-message is-user"><strong>You</strong><div className="chat-message-content">{turn.prompt}</div></article>
        <article className={`chat-message is-assistant${turn.stream.status === "failed" || turn.stream.status === "cancelled" ? " is-interrupted" : ""}`}>
          <strong>HARNS · {turn.stream.status === "cancelled" ? "Stopped" : turn.stream.status === "failed" ? "Interrupted" : "Unverified"}</strong>
          {turn.stream.text && <div className="chat-message-content"><Markdown components={markdownComponents} skipHtml disallowedElements={["img"]} remarkPlugins={[remarkGfm]}>{turn.stream.text}</Markdown></div>}
          {!!turn.stream.tools.length && <small className="chat-status">Tools: {turn.stream.tools.join(", ")}</small>}
          {hasTurnContext(turn.context) && <small className="chat-status" title={[...turn.context.snapshot_ids, ...turn.context.run_ids].join(", ")}>Turn context: {contextSummary(turn.context)}</small>}
          {(turn.stream.status === "cancelled" || turn.stream.status === "failed") && <p className="chat-status">Partial response excluded from conversation history.</p>}
        </article>
      </>}
      <ChatStudyOperations operations={currentOperations} busyId={pending ? "active-stream" : operationBusy} onCheck={view => void reconcileOperation(view, false)} onResume={view => void reconcileOperation(view, true)} onOpenRun={onOpenRun} />
      <ChatStudyResults results={currentResults} onOpenRun={onOpenRun} onDiscussResult={onDiscussResult} />
      {pending && <div className="chat-status" role="status">{stopping ? "Stopping…" : "Responding…"}</div>}
      <div ref={scrollEnd} />
    </div>
    {error && <p className="chat-error" role="alert">{error}</p>}
    <ChatContextChips evidence={selectedEvidence} onRemove={onRemoveEvidence} onStartStudy={startStudy} />
    <ChatAnalysisSettings value={analysis} onChange={setAnalysis} evidence={selectedEvidence} disabled={pending || operationBusy !== null} />
    <form className="chat-composer" onSubmit={event => { event.preventDefault(); void send() }}>
      <textarea aria-label="Message HARNS" placeholder="Ask HARNS a question…" value={draft} disabled={pending} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
        if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send() }
      }} />
      <div className="chat-composer-actions"><small>Enter to send · Shift+Enter for a new line</small><span>{pending ? <button type="button" disabled={stopping} onClick={() => { const current = session.current; if (current) void requestStop(current) }}>{stopping ? "Stopping…" : "Stop"}</button> : <button type="submit" disabled={!connected || !model || !draft.trim() || operationBusy !== null}>Send</button>}</span></div>
    </form>
  </section>
}
