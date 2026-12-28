import { useApplication } from "@/lib/application-client"
import { createPortal } from "react-dom"
import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { applyChatStreamEvents, createChatStreamState, desktopError, providerLabels, unwrapDesktop, type ChatConversation, type ChatConversationSummary, type ChatModelPreference, type ChatStreamState, type DesktopBridge, type RemoteStudyOptions, type StudyOperationView, type ExternalProvider, type ProviderSettings } from "@/lib/desktop"
import { conversationOperationIds, createStudyHandoff, freezeContext, restoreConversationEvidence, visibleStudyResults, type SnapshotEvidence, type ToolReceipt } from "@/lib/chat-evidence"
import type { ResearchChatProps, SelectedEvidence, StudyKind, SubmittedChatContext } from "@/lib/research-workspace"
import { ChatContextChips } from "@/components/chat-context-chips"
import { ChatStudyResults } from "@/components/chat-study-results"
import { captureStudyConfiguration, operationMatchesScope, retainChatOperation, type ChatStudyDraft } from "@/lib/chat-studies"
import { ChatAnalysisSettings } from "@/components/chat-analysis-settings"
import { ChatConversations, ChatConversationTitle } from "@/components/chat-conversations"
import { ChatStudyOperations } from "@/components/chat-study-operations"
import { ChatTurnMessages } from "@/components/chat-turn"
import { acceptStudyOperation } from "@/lib/study-operations"
import { conversationStudyOrigin } from "@/lib/study-operations"
import { addEvidence } from "@/lib/workspace-state"
import { runEvidence } from "@/lib/research-handoff"
import "./chat-conversations.css"

const conversationPageSize = 25
const runtime = "ollama"
const initialAnalysis: ChatStudyDraft = { enabled: false, kind: "weekday", start: "", split: "", as_of: "", descriptive: false, per_side_cost_bps: "" }
type StreamSession = { id: string | null; cancelRequested: boolean; cancelSent: boolean; bridge: DesktopBridge }
type ActiveTurn = { admitted: boolean; prompt: string; turnId: string | null; context: SubmittedChatContext; stream: ChatStreamState }

export function ChatPanel({ sessionsHost, onEnterChat, active, discussRequest, onOpenRun, onDiscussResult, onStartStudy, studyResults }: ResearchChatProps) {
  const { getClient, onReady } = useApplication()
  const [controlled, setControlled] = useState<RemoteStudyOptions | null>(null)
  const [controlledScope, setControlledScope] = useState<string | null>(null)
  const [provider, setProvider] = useState<ExternalProvider | null>(null)
  const [providers, setProviders] = useState<ProviderSettings[]>([])
  const providerProfile = providers.find(profile => profile.provider === provider && profile.credential_configured)
  const [models, setModels] = useState<string[]>([])
  const [model, setModel] = useState("")
  const [connected, setConnected] = useState(false)
  const [connecting, setConnecting] = useState(false)
  const [modelError, setModelError] = useState("")
  const preferredModel = useRef<string | null>(null)
  const [conversations, setConversations] = useState<ChatConversationSummary[]>([])
  const [conversation, setConversation] = useState<ChatConversation | null>(null)
  const [nextOffset, setNextOffset] = useState<number | null>(null)
  const [selectedEvidence, setSelectedEvidence] = useState<SelectedEvidence[]>([])
  const [conversationBusy, setConversationBusy] = useState(false)
  const [conversationError, setConversationError] = useState("")
  const conversationWorking = useRef(false)
  const initialized = useRef(false)
  const lastDiscuss = useRef<ResearchChatProps["discussRequest"]>(null)
  const [pending, setPending] = useState(false)
  const [turn, setTurn] = useState<ActiveTurn | null>(null)
  const [receipts, setReceipts] = useState<Record<string, ToolReceipt[]>>({})
  const [stopping, setStopping] = useState(false)
  const composer = useRef<HTMLTextAreaElement>(null)
  const [draft, setDraft] = useState("")
  const [error, setError] = useState("")
  const [analysis, setAnalysis] = useState(initialAnalysis)
  const [operations, setOperations] = useState<StudyOperationView[]>([])
  const [operationError, setOperationError] = useState("")
  const [operationBusy, setOperationBusy] = useState<string | null>(null)
  const operationWorking = useRef(false)
  const scrollEnd = useRef<HTMLDivElement>(null)
  const generation = useRef(0)
  const session = useRef<StreamSession | null>(null)
  const mounted = useRef(false)
  const conversationReady = conversation !== null
  const scopeAvailable = controlledScope === "" ? Boolean(controlled)
    : controlled?.scopes.some(scope => scope.id === controlledScope) === true

  const connect = useCallback(async () => {
    if (session.current) return
    const current = ++generation.current
    setConnecting(true)
    setConnected(false)
    setModels([])
    setModel("")
    setModelError("")
    try {
      const bridge = getClient()
      if (!bridge) return
      const status = await unwrapDesktop(bridge.get_chat_status({ runtime }))
      if (!mounted.current || current !== generation.current) return
      setConnected(status.connected)
      setModels(status.models)
      const preferred = preferredModel.current
      setModel(preferred && status.models.includes(preferred) ? preferred : status.models[0] ?? "")
      if (status.error) setModelError(status.error)
    } catch (failure) {
      if (mounted.current && current === generation.current) setModelError(desktopError(failure))
    } finally {
      if (mounted.current && current === generation.current) setConnecting(false)
    }
  }, [getClient])

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
      const current = session.current
      session.current = null
      if (current?.id) void current.bridge.cancel_chat_stream({ stream_id: current.id }).catch(() => {})
    }
  }, [])
  useEffect(() => {
    if (!conversationReady) return
    let active = true
    async function load() {
      const bridge = getClient()
      if (!bridge?.get_remote_study_options) return
      try {
        const options = await unwrapDesktop(bridge.get_remote_study_options({}))
        if (active) setControlled(options.configured ? options : null)
      } catch (failure) {
        if (active) setError(desktopError(failure))
      }
    }
    void load()
    const unsubscribe = onReady(() => void load())
    return () => { active = false; unsubscribe() }
  }, [conversationReady, getClient, onReady])

  useEffect(() => {
    if (!active) return
    let current = true
    async function load() {
      const bridge = getClient()
      if (!bridge?.get_provider_settings) return
      try {
        const settings = await unwrapDesktop(bridge.get_provider_settings())
        if (current) setProviders(settings)
      } catch (failure) {
        if (current) setError(desktopError(failure))
      }
    }
    void load()
    const unsubscribe = onReady(() => void load())
    return () => { current = false; unsubscribe() }
  }, [active, getClient, onReady])

  const runConversationAction = useCallback(async (task: (bridge: DesktopBridge) => Promise<void>) => {
    if (conversationWorking.current) return false
    const bridge = getClient()
    if (!bridge) { setConversationError("Open the HARNS desktop app to access saved conversations."); return false }
    conversationWorking.current = true
    setConversationBusy(true)
    setConversationError("")
    try {
      await task(bridge)
      return true
    } catch (failure) {
      setConversationError(desktopError(failure))
      return false
    } finally {
      conversationWorking.current = false
      setConversationBusy(false)
    }
  }, [getClient])

  const rememberConversation = useCallback((updated: ChatConversationSummary) => {
    setConversations(current => [updated, ...current.filter(item => item.conversation_id !== updated.conversation_id)]
      .sort((first, second) => second.updated_at.localeCompare(first.updated_at) || second.conversation_id.localeCompare(first.conversation_id)))
  }, [])

  const applyConversation = useCallback((detail: ChatConversation) => {
    setConversation(detail)
    setSelectedEvidence(restoreConversationEvidence(detail))
    setDraft("")
    setTurn(null)
    setAnalysis(initialAnalysis)
    setError("")
    setOperationError("")
  }, [])

  const loadConversations = useCallback((allowCreate = true) => runConversationAction(async bridge => {
    const page = await unwrapDesktop(bridge.list_chat_conversations({ offset: 0, limit: conversationPageSize }))
    const selected = page.active_conversation_id ?? page.conversations[0]?.conversation_id
    if (!selected && !allowCreate) return
    const [detail, preference] = await Promise.all([
      selected ? unwrapDesktop(bridge.get_chat_conversation({ conversation_id: selected })) : unwrapDesktop(bridge.create_chat_conversation({})),
      unwrapDesktop(bridge.get_chat_model_preference()),
    ])
    if (!mounted.current) return
    preferredModel.current = preference?.model ?? null
    setConversations(page.conversations)
    setNextOffset(page.next_offset)
    rememberConversation(detail)
    applyConversation(detail)
    initialized.current = true
  }), [applyConversation, rememberConversation, runConversationAction])

  useEffect(() => {
    let mountedEffect = true
    const load = () => { if (mountedEffect && !initialized.current && getClient()) void loadConversations(active) }
    void Promise.resolve().then(load)
    const unsubscribe = onReady(load)
    return () => { mountedEffect = false; unsubscribe() }
  }, [active, loadConversations, getClient, onReady])

  const saveEvidence = useCallback((next: SelectedEvidence[]) => {
    if (!conversation) return Promise.resolve(false)
    return runConversationAction(async bridge => {
      const summary = await unwrapDesktop(bridge.set_chat_conversation_context({ conversation_id: conversation.conversation_id, context: freezeContext(next) }))
      setSelectedEvidence(next)
      setConversation(current => current && { ...current, ...summary })
      rememberConversation(summary)
    })
  }, [conversation, rememberConversation, runConversationAction])

  const startingTurn = pending && !turn?.admitted
  useEffect(() => {
    if (!discussRequest || lastDiscuss.current === discussRequest || !conversation || conversationBusy || startingTurn) return
    lastDiscuss.current = discussRequest
    const selection = addEvidence(selectedEvidence, discussRequest.evidence)
    void Promise.resolve().then(async () => {
      if (selection.error) { setConversationError(selection.error); return }
      if (selection.evidence !== selectedEvidence && !await saveEvidence(selection.evidence)) return
      const question = discussRequest.question
      if (question) setDraft(previous => previous ? previous + "\n" + question : question)
    })
  }, [conversation, conversationBusy, discussRequest, saveEvidence, selectedEvidence, startingTurn])

  const conversationId = conversation?.conversation_id
  const operationIds = useMemo(() => conversationOperationIds({ turns: conversation?.turns ?? [], operation_ids: conversation?.operation_ids ?? [] }), [conversation?.turns, conversation?.operation_ids])
  useEffect(() => {
    const bridge = getClient()
    if (!bridge || !operationIds.length) return
    let active = true
    async function loadLinkedOperations(api: DesktopBridge) {
      let failed = false
      for (const id of operationIds) {
        if (!active) return
        try {
          const view = await unwrapDesktop(api.get_study_operation({ operation_id: id }))
          if (view.operation.operation_id !== id || conversationStudyOrigin(view.operation.origin)?.conversation_id !== conversationId) throw new Error("Linked study identity mismatch.")
          if (active) setOperations(current => retainChatOperation(current, view))
        } catch {
          failed = true
        }
      }
      if (active) setOperationError(failed ? "A linked study could not be loaded. Reopen this conversation or check History." : "")
    }
    void loadLinkedOperations(bridge)
    return () => { active = false }
  }, [conversationId, operationIds, getClient])

  useEffect(() => { scrollEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }) }, [conversationId, pending, turn, studyResults])

  function chooseConversation(id: string) {
    if (session.current || operationWorking.current) return
    void runConversationAction(async bridge => {
      const detail = await unwrapDesktop(bridge.get_chat_conversation({ conversation_id: id }))
      if (id === conversationId) {
        setConversation(detail)
        setSelectedEvidence(restoreConversationEvidence(detail))
        setTurn(null)
        setError("")
      } else applyConversation(detail)
      rememberConversation(detail)
    })
  }

  function newConversation() {
    if (session.current || operationWorking.current) return
    void runConversationAction(async bridge => {
      const detail = await unwrapDesktop(bridge.create_chat_conversation({}))
      applyConversation(detail)
      rememberConversation(detail)
      setNextOffset(offset => offset === null ? null : offset + 1)
    })
  }

  function listMoreConversations() {
    if (nextOffset === null) return
    void runConversationAction(async bridge => {
      const page = await unwrapDesktop(bridge.list_chat_conversations({ offset: nextOffset, limit: conversationPageSize }))
      setConversations(current => [...current, ...page.conversations.filter(item => !current.some(existing => existing.conversation_id === item.conversation_id))])
      setNextOffset(page.next_offset)
    })
  }

  function loadEarlierTurns() {
    if (!conversationId || conversation?.before_turn == null) return
    const cursor = conversation.before_turn
    void runConversationAction(async bridge => {
      const detail = await unwrapDesktop(bridge.get_chat_conversation({ conversation_id: conversationId, before_turn: cursor }))
      setConversation(current => current && {
        ...current, turns: [...detail.turns, ...current.turns], before_turn: detail.before_turn,
        operation_ids: [...new Set([...current.operation_ids, ...detail.operation_ids])],
      })
    })
  }

  function renameConversation(title: string) {
    if (!conversationId || session.current) return Promise.resolve(false)
    return runConversationAction(async bridge => {
      const summary = await unwrapDesktop(bridge.rename_chat_conversation({ conversation_id: conversationId, title }))
      setConversation(current => current && { ...current, ...summary })
      rememberConversation(summary)
    })
  }

  function saveModelPreference(preference: ChatModelPreference) {
    if (session.current) return
    void runConversationAction(async bridge => {
      const saved = await unwrapDesktop(bridge.set_chat_model_preference(preference))
      preferredModel.current = saved.model
      if (saved.model && models.includes(saved.model)) setModel(saved.model)
    })
  }

  function discussRun(runId: string) {
    const next = addEvidence(selectedEvidence, runEvidence(runId, null))
    if (next.error) setConversationError(next.error)
    else if (next.evidence !== selectedEvidence) void saveEvidence(next.evidence)
  }

  async function requestStop(current: StreamSession) {
    current.cancelRequested = true
    setStopping(true)
    if (!current.id || current.cancelSent) return
    current.cancelSent = true
    try {
      await unwrapDesktop(current.bridge.cancel_chat_stream({ stream_id: current.id }))
    } catch (failure) {
      if (mounted.current && session.current === current) {
        current.cancelSent = false
        setStopping(false)
        setError(`Stop failed. ${desktopError(failure)}`)
      }
    }
  }

  function applyLatestConversation(detail: ChatConversation) {
    setConversation(previous => {
      if (!previous || previous.conversation_id !== detail.conversation_id) return detail
      const first = detail.turns[0]?.position
      const earlier = first === undefined ? [] : previous.turns.filter(item => item.position < first)
      return earlier.length ? { ...detail, turns: [...earlier, ...detail.turns], before_turn: previous.before_turn } : detail
    })
    rememberConversation(detail)
  }

  async function sendControlled(bridge: DesktopBridge, question: string, identity: string, scope: string) {
    const current: StreamSession = { id: null, cancelRequested: false, cancelSent: false, bridge }
    const payload = { conversation_id: identity, turn_id: crypto.randomUUID(), question }
    session.current = current
    setPending(true)
    setError("")
    try {
      if (scope === "") {
        if (!bridge.run_remote_chat) throw new Error("Controlled conversation is unavailable.")
        await unwrapDesktop(bridge.run_remote_chat(payload))
      } else {
        if (!bridge.run_remote_study) throw new Error("Controlled research is unavailable.")
        await unwrapDesktop(bridge.run_remote_study({ ...payload, scope_id: scope }))
      }
      if (mounted.current && session.current === current) setDraft("")
    } catch (failure) {
      if (mounted.current && session.current === current) setError(desktopError(failure))
    } finally {
      try {
        const detail = await unwrapDesktop(bridge.get_chat_conversation({ conversation_id: identity }))
        if (mounted.current && session.current === current) applyLatestConversation(detail)
      } catch (failure) {
        if (mounted.current && session.current === current) setError(desktopError(failure))
      } finally {
        if (session.current === current) {
          session.current = null
          if (mounted.current) setPending(false)
        }
      }
    }
  }

  async function send() {
    const content = draft.trim()
    if (!content || !conversationId || session.current || operationWorking.current || conversationWorking.current) return
    if (new TextEncoder().encode(content).length > 16384) { setError("Messages can contain up to 16 KiB of text."); return }
    const bridge = getClient()
    if (!bridge) { setError("The desktop connection is unavailable."); return }
    if (controlledScope !== null) {
      if (!scopeAvailable || new TextEncoder().encode(content).length > 2048) {
        setError("Controlled requests require a configured model and up to 2 KiB of text.")
        return
      }
      await sendControlled(bridge, content, conversationId, controlledScope)
      return
    }
    if (provider ? !providerProfile : !model || !connected) return
    const context = freezeContext(selectedEvidence)
    if (provider && (!context.run_ids.length || new TextEncoder().encode(content).length > 4096)) {
      setError("Attach a verified weekday or technical-event report and enter a question up to 4 KiB.")
      return
    }
    let study: ReturnType<typeof captureStudyConfiguration>
    try { study = provider ? undefined : captureStudyConfiguration(analysis, selectedEvidence) }
    catch (failure) { setError(desktopError(failure)); return }
    if (study) setAnalysis(value => ({ ...value, enabled: false }))
    const current: StreamSession = { id: null, cancelRequested: false, cancelSent: false, bridge }
    session.current = current
    let turnId: string | null = null
    let stream = createChatStreamState("")
    const isCurrent = () => mounted.current && session.current === current
    const updateTurn = () => { if (isCurrent()) setTurn({ admitted: current.id !== null, prompt: content, turnId, context, stream }) }
    setDraft("")
    setPending(true)
    setStopping(false)
    setError("")
    updateTurn()
    try {
      let started
      if (providerProfile) {
        if (!bridge.start_provider_stream) throw new Error("External providers require the native app.")
        started = await unwrapDesktop(bridge.start_provider_stream({
          conversation_id: conversationId, provider: providerProfile.provider,
          model: providerProfile.model, prompt: content, context,
        }))
        if (started === null) {
          if (isCurrent()) {
            setDraft(content)
            setTurn(null)
            session.current = null
            setPending(false)
            setStopping(false)
          }
          return
        }
      } else {
        started = await unwrapDesktop(bridge.start_chat_stream({ conversation_id: conversationId, request: { runtime, model, prompt: content, context, ...(study ? { study } : {}) } }))
      }
      current.id = started.stream_id
      turnId = started.turn_id
      stream = createChatStreamState(started.stream_id)
      if (!isCurrent()) { void bridge.cancel_chat_stream({ stream_id: started.stream_id }).catch(() => {}); return }
      updateTurn()
      if (current.cancelRequested) await requestStop(current)
      while (isCurrent()) {
        const response = await unwrapDesktop(bridge.read_chat_stream({ stream_id: started.stream_id }))
        if (!isCurrent()) return
        stream = applyChatStreamEvents(stream, started.stream_id, response.events, response.operations)
        if (study) {
          for (const view of stream.operations) {
            if (!operationMatchesScope(view, { ...study, origin: { conversation_id: conversationId, turn_id: started.turn_id } })) throw new Error("Study receipt does not match this message. Check History.")
            setOperations(current => retainChatOperation(current, view))
          }
        }
        if (stream.status !== "active") break
        updateTurn()
        if (!response.active) throw new Error("The response ended before providing a status.")
        await new Promise(resolve => setTimeout(resolve, 100))
      }
    } catch (failure) {
      if (current.id) await bridge.cancel_chat_stream({ stream_id: current.id }).catch(() => {})
      stream = { ...stream, status: "failed", error: desktopError(failure), result: null }
    }

    if (!isCurrent()) return
    try {
      const detail = await unwrapDesktop(bridge.get_chat_conversation({ conversation_id: conversationId }))
      if (!isCurrent()) return
      applyLatestConversation(detail)
      const stored = detail.turns.find(item => item.turn_id === turnId)
      if (stored?.status === "completed") {
        const toolCalls = stream.result?.tool_calls
        if (toolCalls?.length) setReceipts(current => ({ ...current, [stored.turn_id]: toolCalls }))
        setTurn(null)
        setError("")
      } else {
        setDraft(content)
        if (stream.status === "failed") setError(stream.error)
        if (stored) updateTurn()
        else setTurn(null)
      }
    } catch (failure) {
      if (isCurrent()) {
        setTurn(null)
        setError(`Could not reload the saved response. Reopen this conversation to check its status. ${desktopError(failure)}`)
      }
    } finally {
      if (isCurrent()) {
        session.current = null
        setPending(false)
        setStopping(false)
      }
    }
  }

  async function reconcileOperation(view: StudyOperationView, execute: boolean) {
    if (operationWorking.current || session.current || conversationWorking.current) return
    const bridge = getClient()
    if (!bridge) return
    const operation = view.operation
    operationWorking.current = true
    setOperationBusy(operation.operation_id)
    setOperationError("")
    try {
      const next = await unwrapDesktop(execute ? bridge.execute_study_operation({ operation_id: operation.operation_id }) : bridge.get_study_operation({ operation_id: operation.operation_id }))
      acceptStudyOperation(operation, next)
      if (mounted.current) setOperations(current => retainChatOperation(current, next))
    } catch (failure) {
      if (mounted.current) setOperationError(`Study outcome is unknown. Check the same operation in History. ${desktopError(failure)}`)
    } finally {
      operationWorking.current = false
      if (mounted.current) setOperationBusy(null)
    }
  }

  function startStudy(kind: StudyKind, evidence: SnapshotEvidence) {
    if (!conversationId) return
    onStartStudy(createStudyHandoff(conversationId, turn?.turnId ?? conversation?.turns.at(-1)?.turn_id ?? crypto.randomUUID(), kind, evidence.snapshot))
  }

  const currentResults = conversationId ? visibleStudyResults(studyResults, conversationId) : []
  const currentOperations = operations.filter(view => conversationStudyOrigin(view.operation.origin)?.conversation_id === conversationId && !currentResults.some(result => result.report.view.run.run_id === view.run?.run_id))
  const savedTurns = conversation?.turns ?? []
  const standaloneTurn = turn && !savedTurns.some(item => item.turn_id === turn.turnId) ? turn : null
  const disableNavigation = pending || conversationBusy || operationBusy !== null
  const canSend = provider ? Boolean(providerProfile && selectedEvidence.some(item => item.kind === "run"))
    : controlledScope === null ? connected && Boolean(model) : scopeAvailable

  return <section className="chat-panel" aria-label="Research conversation">
    {sessionsHost && createPortal(<ChatConversations current={conversation} conversations={conversations} disabled={disableNavigation} hasMore={nextOffset !== null} onOpen={id => { onEnterChat(); chooseConversation(id) }} onCreate={() => { onEnterChat(); if (conversation) newConversation() }} onMore={listMoreConversations} />, sessionsHost)}
    <div className="chat-conversation-layout">
      <div className="chat-conversation-main">
        <div className="conversation-heading-row">
          <ChatConversationTitle key={conversationId} conversation={conversation} disabled={disableNavigation} onRename={renameConversation} />
        </div>
        <div className="chat-toolbar">
          {(controlled || controlledScope !== null || provider || providers.some(profile => profile.credential_configured)) && <select aria-label="Research mode"
            value={provider ? `external:${provider}` : controlledScope ?? "local-chat"} disabled={disableNavigation || !conversationReady}
            onChange={event => {
              const value = event.target.value
              const selected = providers.find(profile => `external:${profile.provider}` === value)
              setProvider(selected?.provider ?? null)
              setControlledScope(selected || value === "local-chat" ? null : value)
              setError("")
            }}>
            <option value="local-chat">Local chat</option>
            {providers.filter(profile => profile.credential_configured).map(profile =>
              <option key={profile.provider} value={`external:${profile.provider}`}>{providerLabels[profile.provider]}</option>)}
            {provider && !providerProfile && <option value={`external:${provider}`} disabled>{providerLabels[provider]} unavailable</option>}
            {controlled && <option value="">Controlled conversation</option>}
            {controlledScope !== null && !scopeAvailable &&
              <option value={controlledScope} disabled>Selected scope unavailable</option>}
            {controlled?.scopes.map(scope => <option key={scope.id} value={scope.id}>{scope.label} ({scope.as_of})</option>)}
          </select>}
          {controlledScope === null && !provider && <>
            <select aria-label="Local model" value={model} disabled={pending || connecting || !models.length || conversationBusy} onChange={event => saveModelPreference({ runtime, model: event.target.value })}>
              {!models.length && <option value="">No model available</option>}
              {models.map(name => <option key={name} value={name}>{name.split("/").filter(Boolean).at(-1)?.replace(/-[a-f0-9]{40}$/, "") ?? name}</option>)}
            </select>
            <button type="button" disabled={connecting || pending || !conversationReady} onClick={() => void connect()}>{connecting ? "Connecting…" : "Connect"}</button>
            <span className="chat-status" role="status">{connected ? "Ollama connected" : "Ollama offline"}</span>
          </>}
          {controlledScope !== null && <span className="chat-status" role="status">{controlled?.model ?? "Unavailable"}</span>}
          {provider && <span className="chat-status">{providerProfile ? "Uses selected weekday and technical-event reports · confirms each send" : "Check this provider in Settings"}</span>}
        </div>
        <div className="chat-messages" aria-live="polite" aria-busy={pending}>
          {!conversation && <div className="chat-empty"><h2>{conversationBusy ? "Opening conversations…" : "Local conversations"}</h2>
            {!conversationBusy && <button type="button" className="text-button chat-model-settings" onClick={() => void loadConversations()}>Load conversations</button>}
          </div>}
          {conversation && !savedTurns.length && !turn && !currentResults.length && !currentOperations.length && <div className="chat-empty">
            <h2>What would you like to research?</h2>
            <div className="chat-starters">{["Which price snapshots are saved?", "What was my most recent study?"].map(question =>
              <button key={question} type="button" disabled={Boolean(draft)} onClick={() => { setDraft(question); composer.current?.focus() }}>{question}</button>)}</div>
          </div>}
          {conversation?.before_turn != null && <button type="button" className="text-button chat-older-turns" disabled={disableNavigation} onClick={loadEarlierTurns}>Load earlier messages</button>}
          {savedTurns.map(item => <ChatTurnMessages key={item.turn_id} research={Boolean(item.routing_receipt_id || item.study_result)} provider={item.runtime === "openai" || item.runtime === "anthropic" ? item.runtime : undefined} remoteChat={item.runtime === "remote_study"} studyResult={item.study_result} prompt={item.prompt} answer={item.answer ?? (turn?.turnId === item.turn_id ? turn.stream.text : "")} status={item.status} context={item.context} runIds={item.cited_run_ids} receipts={receipts[item.turn_id]} onOpenRun={onOpenRun} />)}
          {standaloneTurn && <ChatTurnMessages prompt={standaloneTurn.prompt} answer={standaloneTurn.stream.text} status={standaloneTurn.stream.status === "failed" ? "failed" : standaloneTurn.stream.status === "cancelled" ? "stopped" : "active"} context={standaloneTurn.context} tools={standaloneTurn.stream.tools} onOpenRun={onOpenRun} />}
          <ChatStudyOperations operations={currentOperations} busyId={disableNavigation ? operationBusy ?? "chat-busy" : null} onCheck={view => void reconcileOperation(view, false)} onResume={view => void reconcileOperation(view, true)} onOpenRun={onOpenRun} onDiscussRun={discussRun} />
          <ChatStudyResults results={currentResults} onOpenRun={onOpenRun} onDiscussResult={onDiscussResult} />
          {pending && <div className="chat-status" role="status">{stopping ? "Stopping…" : "Responding…"}</div>}
          <div ref={scrollEnd} />
        </div>
        {[conversationError, !provider && modelError, operationError, error].filter(Boolean).map((message, index) => <p key={index} className="chat-error" role="alert">{message}</p>)}
          {controlledScope === null && <ChatContextChips evidence={selectedEvidence} disabled={conversationBusy || startingTurn} onRemove={(kind, id) => void saveEvidence(selectedEvidence.filter(item => item.kind !== kind || item.id !== id))} onStartStudy={startStudy} />}
          {controlledScope === null && !provider && <ChatAnalysisSettings value={analysis} onChange={setAnalysis} evidence={selectedEvidence} disabled={disableNavigation || !conversation} />}
          <form className="chat-composer" onSubmit={event => { event.preventDefault(); void send() }}>
            <textarea ref={composer} aria-label="Message HARNS" placeholder="Ask HARNS a question…" value={draft} disabled={pending || !conversation} onChange={event => setDraft(event.target.value)} onKeyDown={event => {
              if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); void send() }
            }} />
            <div className="chat-composer-actions"><small>Enter to send · Shift+Enter for a new line</small><span>{pending ? controlledScope === null && <button type="button" disabled={stopping} onClick={() => { const current = session.current; if (current) void requestStop(current) }}>{stopping ? "Stopping…" : "Stop"}</button> : <button type="submit" disabled={!conversation || !canSend || !draft.trim() || disableNavigation}>Send</button>}</span></div>
          </form>
      </div>
    </div>
  </section>
}
