import { useEffect, useEffectEvent, useRef, useState, type FormEvent, type ReactNode, type RefObject } from "react"
import { ArrowRight, Check, Database, FileText, RefreshCw, ShieldCheck } from "lucide-react"
import { CatchUpStudy } from "@/components/catch-up-study"
import { DisclosureStudy } from "@/components/disclosure-study"
import { StudyFollowupLink } from "@/components/study-followup-link"
import { FxStockStudy } from "@/components/fx-stock-study"
import { ResearchContextSources } from "@/components/research-context-sources"
import { LocalModelSettingsPanel } from "@/components/local-model-settings"
import { RetainedMeasurements } from "@/components/retained-measurements"
import { RetainedStudyEvidence } from "@/components/retained-study-evidence"
import { studyEvidencePolicy } from "@/lib/study-evidence"
import { catchUpRequest, initialCatchUpDraft, type CatchUpDraft } from "@/lib/catch-up-study"
import { disclosureStudyRequest, initialDisclosureDraft, type DisclosureDraft } from "@/lib/disclosure-study"
import { emptyResearchContextCatalog, fxStockRequest, initialFxStockDraft, retainResearchContext, type FxStockDraft } from "@/lib/fx-stock-study"
import { desktopError, getDesktopBridge, onDesktopReady, technicalIndicatorDefaults, technicalTrendDefaults, unwrapDesktop, type AssetRange, type ClientConfig, type JsonObject, type JsonValue, type ResearchContextRecord, type ResearchReport, type ScenarioKind, type Snapshot, type StoredStudy, type StudyFollowupOrigin, type StudyOperationKind, type StudyOperationView, type StudyOperationRequest, type Workspace } from "@/lib/desktop"

import type { ResearchPanelProps, StudyHandoff, StudyKind } from "@/lib/research-workspace"
import { buildStudyResult, dequeueInspection, enqueueInspection, freezeWeekdayParameters, handoffAfterResult, nextHandoffBinding, retainStudyResult, runEvidence, snapshotEvidence, shouldApplyStudyHandoff, studyFormModeForHandoff, studyRunNotice, type StudyFormMode } from "@/lib/research-handoff"

import { acceptStudyOperation, canResumeOperation, createStudySubmission, mergeStudyOperation, operationLabel, operationReceiptMismatch, operationReport, operationSnapshotIds, sameMountOrigin, studyOperationTitles, type StudySubmission } from "@/lib/study-operations"

const scenarios: { kind: ScenarioKind; title: string; detail: string }[] = [
  { kind: "catch-up", title: "Sector catch-up", detail: "Relative lag and historical catch-up outcomes" },
  { kind: "weekday", title: "Weekday patterns", detail: "Calendar sequences and out-of-sample evaluation" },
  { kind: "technical-events", title: "Technical reversals", detail: "Retained indicator events and forward windows" },
  { kind: "disclosure-reaction", title: "Disclosure reactions", detail: "Published fundamentals and subsequent price reactions" },
  { kind: "fx-stock", title: "FX and stock context", detail: "Retained currency and stock association" },
]
function titleFor(kind: string | null) { return scenarios.find(item => item.kind === kind)?.title ?? "Weekday study" }
function label(value: string) { return value.replaceAll("_", " ").toLowerCase() }
function shortId(value: string) { return value.slice(0, 8) }
function text(value: JsonValue | undefined) { return typeof value === "string" ? value : null }
function list(value: JsonValue | undefined): string[] { return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [] }
function object(value: JsonValue | undefined) { return value && typeof value === "object" && !Array.isArray(value) ? value : null }
function validDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false
  const parsed = new Date(`${value}T00:00:00Z`)
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value
}
function Field({ children, label: name, hint }: { children: ReactNode; label: string; hint?: string }) {
  return <label className="field"><span>{name}</span>{children}{hint && <small>{hint}</small>}</label>
}
function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty-state"><Database size={24} aria-hidden="true" /><h3>{title}</h3><p>{children}</p></div>
}

export function LocalResearchPanel({ page, onNavigate, onDiscuss, studyHandoff, onStudyResult, requestedRunId, assetAction }: ResearchPanelProps) {
  const [connected, setConnected] = useState(() => Boolean(getDesktopBridge()))
  const [workspace, setWorkspace] = useState<Workspace | null>(null)
  const [clientConfig, setClientConfig] = useState<ClientConfig | null>(null)
  const [copiedConfig, setCopiedConfig] = useState(false)
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [refreshWarning, setRefreshWarning] = useState("")
  const [capture, setCapture] = useState({ symbol: "", start: "", end: "" })
  const [selected, setSelected] = useState<Snapshot | null>(null)
  const snapshotId = selected?.snapshot_id ?? ""
  const [parameters, setParameters] = useState({ start: "", split: "", as_of: "", per_side_cost_bps: "0" })
  const [descriptive, setDescriptive] = useState(false)
  const [studyMode, setStudyMode] = useState<StudyFormMode>("new")
  const [catchUp, setCatchUp] = useState(initialCatchUpDraft)
  const [disclosure, setDisclosure] = useState(initialDisclosureDraft)
  const [fxStock, setFxStock] = useState(initialFxStockDraft)
  const [followup, setFollowup] = useState<StudyFollowupOrigin | null>(null)
  const [contextCatalog, setContextCatalog] = useState(emptyResearchContextCatalog)
  const [contextLoading, setContextLoading] = useState(false)
  const [contextError, setContextError] = useState("")
  const [focusContextSources, setFocusContextSources] = useState(false)
  const registeredContext = useRef(new Map<string, ResearchContextRecord>())
  const contextRead = useRef(false)
  const contextLoaded = useRef(false)
  const [technical, setTechnical] = useState({ horizons: "1, 3, 5, 10", high_volume_ratio: "1.5", min_sample: "20", persistence: "3" })
  const [reviewKind, setReviewKind] = useState<ScenarioKind>("catch-up")
  const [studyId, setStudyId] = useState("")
  const [reviewConsent, setReviewConsent] = useState(false)
  const [quarantineId, setQuarantineId] = useState("")
  const [quarantineConsent, setQuarantineConsent] = useState(false)
  const [report, setReport] = useState<ResearchReport | null>(null)
  const [pendingRegistrations, setPendingRegistrations] = useState<StudySubmission[]>([])
  const [operations, setOperations] = useState<StudyOperationView[]>([])
  const [operationOffset, setOperationOffset] = useState(0)
  const [nextOperationOffset, setNextOperationOffset] = useState<number | null>(null)
  const [filter, setFilter] = useState("")
  const [validation, setValidation] = useState({ page, message: "" })
  const formError = validation.page === page ? validation.message : ""
  function setFormError(message: string) { setValidation({ page, message }) }
  const captureAttempt = useRef<string | null>(null)
  const runAttempt = useRef<string | null>(null)
  const technicalAttempt = useRef<string | null>(null)
  const catchUpAttempt = useRef<string | null>(null)
  const disclosureAttempt = useRef<string | null>(null)
  const fxStockAttempt = useRef<string | null>(null)
  const reviewAttempt = useRef<string | null>(null)
  const quarantineAttempt = useRef<string | null>(null)
  const quarantineParent = useRef<string | null>(null)
  const busy = useRef(false)
  const mounted = useRef(false)
  const inspector = useRef<HTMLElement>(null)
  const handoffBinding = useRef<StudyHandoff | null>(null)
  const appliedHandoff = useRef<string | null>(null)
  const appliedAssetAction = useRef<string | null>(null)
  const emittedResults = useRef<ReadonlySet<string>>(new Set())
  const studySubmissions = useRef(new Map<string, StudySubmission>())
  const localOperationIds = useRef(new Set<string>())
  const submittedBindings = useRef(new Map<string, StudyHandoff | null>())
  const requestedInspection = useRef<string | null>(null)
  const inspectionQueue = useRef<string[]>([])
  const previousPage = useRef(page)
  const historyRefreshRequested = useRef(false)

  useEffect(() => {
    mounted.current = true
    const load = async () => {
      const api = getDesktopBridge()
      if (!api || busy.current) return
      busy.current = true; setConnected(true); setPending("workspace")
      try {
        const data = await unwrapDesktop(api.get_workspace())
        if (mounted.current) setWorkspace(data)
        try { await loadOperations(0) } catch { if (mounted.current) setRefreshWarning("Study operations could not refresh. Known operation receipts remain available; refresh History to retry.") }
        const config = await api.get_client_config()
        if (config.ok && mounted.current) setClientConfig(config.data)
      }
      catch (failure) { if (mounted.current) setError(desktopError(failure)) }
      finally { busy.current = false; if (mounted.current) setPending(null) }
    }
    const unsubscribe = onDesktopReady(() => { void load() })
    void load()
    return () => { mounted.current = false; unsubscribe() }
  }, [])
  useEffect(() => {
    if (page !== "history" || !report) return
    inspector.current?.focus({ preventScroll: true })
    inspector.current?.scrollIntoView({ block: "start", behavior: "smooth" })
  }, [page, report])

  const refreshHistoryOnEntry = useEffectEvent(() => {
    if (previousPage.current !== page) {
      previousPage.current = page
      historyRefreshRequested.current = page === "history"
    }
    if (page !== "history" || !historyRefreshRequested.current || busy.current || !connected) return
    historyRefreshRequested.current = false
    void refresh()
  })
  useEffect(() => { refreshHistoryOnEntry() }, [page, pending, connected])

  async function refreshContext(offset?: number) {
    if (contextRead.current) return
    const api = getDesktopBridge()
    if (!api?.get_research_context_catalog) {
      setContextError("Retained research context requires the native app.")
      return
    }
    contextRead.current = true; setContextLoading(true); setContextError("")
    try {
      const catalog = await unwrapDesktop(offset === undefined
        ? api.get_research_context_catalog()
        : api.get_research_context_catalog({ offset }))
      contextLoaded.current = true
      setContextCatalog(current => {
        const retained = offset === undefined
          ? [...registeredContext.current.values()]
          : [...current.macro_contexts, ...current.macro_bundles, ...current.context_selections, ...current.source_manifests]
        return retained.reverse().reduce(retainResearchContext, {
          ...catalog, omitted: (catalog.omitted ?? 0) + (offset === undefined ? 0 : current.omitted ?? 0),
        })
      })
    } catch (failure) {
      setContextError(desktopError(failure))
    } finally {
      contextRead.current = false; setContextLoading(false)
    }
  }
  const refreshContextOnEntry = useEffectEvent(() => { if (!contextLoaded.current) void refreshContext() })
  useEffect(() => {
    if (!connected || (page !== "sources" && (page !== "study" || studyMode !== "fx-stock"))) return
    const frame = requestAnimationFrame(() => refreshContextOnEntry())
    return () => cancelAnimationFrame(frame)
  }, [connected, page, studyMode])

  useEffect(() => {
    if (page !== "sources" || !focusContextSources) return
    const frame = requestAnimationFrame(() => {
      document.getElementById("research-context")?.focus()
      setFocusContextSources(false)
    })
    return () => cancelAnimationFrame(frame)
  }, [focusContextSources, page])
  function openContextSources() {
    setFocusContextSources(true)
    onNavigate("sources")
  }

  function rememberContext(record: ResearchContextRecord) {
    registeredContext.current.set(record.reference.key, record)
    setContextCatalog(current => retainResearchContext(current, record))
  }

  async function perform(name: string, action: () => Promise<void>) {
    if (busy.current) return
    busy.current = true; setPending(name); setError(""); setNotice(""); setRefreshWarning("")
    try { await action() } catch (failure) { setError(desktopError(failure)) }
    finally { busy.current = false; setPending(null) }
  }
  async function reloadAfterWrite() {
    const api = getDesktopBridge()
    if (!api) return
    try { setWorkspace(await unwrapDesktop(api.get_workspace())) }
    catch { setRefreshWarning("The operation was saved, but the record list could not refresh. Refresh records to update the list.") }
  }
  async function refresh() {
    const api = getDesktopBridge()
    if (api) await perform("workspace", async () => {
      const outcomes = await Promise.allSettled([unwrapDesktop(api.get_workspace()), loadOperations(0)])
      if (outcomes[0].status === "fulfilled") setWorkspace(outcomes[0].value)
      if (outcomes.some(outcome => outcome.status === "rejected")) setRefreshWarning("Some records could not refresh. Known operation identities and receipts were preserved.")
    })
  }
  function rememberOperation(view: StudyOperationView, local = false) {
    if (local) localOperationIds.current.add(view.operation.operation_id)
    setOperations(current => {
      const prior = current.find(item => item.operation.operation_id === view.operation.operation_id)
      const retained = mergeStudyOperation(prior, view)
      return [retained, ...current.filter(item => item.operation.operation_id !== view.operation.operation_id)]
    })
  }
  async function loadOperations(offset: number) {
    const api = getDesktopBridge()
    if (!api) return
    const page = await unwrapDesktop(api.list_study_operations({ offset, limit: 20 }))
    if (!mounted.current) return
    setOperationOffset(offset); setNextOperationOffset(page.next_offset)
    setOperations(current => {
      const loaded = page.operations.map(view => {
        const prior = current.find(item => item.operation.operation_id === view.operation.operation_id)
        return mergeStudyOperation(prior, view)
      })
      return [...current.filter(item => localOperationIds.current.has(item.operation.operation_id) && !loaded.some(view => view.operation.operation_id === item.operation.operation_id)), ...loaded]
    })
  }
  function showOperation(view: StudyOperationView) {
    rememberOperation(view)
    const savedReport = operationReport(view)
    setNotice(operationLabel(view))
    if (view.error) setError(view.error.message)
    if (!savedReport) return
    setReport(savedReport)
    const submission = studySubmissions.current.get(view.operation.submission_id) ?? null
    if (submission && (submission.kind === "weekday" || submission.kind === "technical") && "snapshot_id" in submission.request && sameMountOrigin(submission, view)) {
      const submittedParameters = { ...submission.request.parameters, descriptive: submission.request.descriptive } as JsonObject
      retainConversationResult(submission.submission_id, submission.kind, submission.request.snapshot_id, submittedParameters, savedReport)
    }
  }
  async function reconcileOperation(view: StudyOperationView, execute: boolean) {
    const api = getDesktopBridge()
    if (!api) return
    await perform(execute ? "study-operation" : "operation-status", async () => {
      try {
        const result = await unwrapDesktop(execute ? api.execute_study_operation({ operation_id: view.operation.operation_id }) : api.get_study_operation({ operation_id: view.operation.operation_id }))
        acceptStudyOperation(view.operation, result)
        const known = studySubmissions.current.get(view.operation.submission_id)
        if (known) {
          studySubmissions.current.set(known.submission_id, acceptStudyOperation(known, result))
          setPendingRegistrations(current => current.filter(item => item.submission_id !== known.submission_id))
        }
        showOperation(result)
        if (operationReport(result)) clearStudyAttempts(result.operation.submission_id)
        if (execute) await reloadAfterWrite()
      } catch (failure) {
        setError(`Operation outcome is unknown. Its identity is preserved. Check status in History. ${desktopError(failure)}`)
      }
    })
  }
  function clearStudyAttempts(submissionId: string) {
    for (const attempt of [runAttempt, technicalAttempt, catchUpAttempt, disclosureAttempt, fxStockAttempt]) {
      if (attempt.current === submissionId) attempt.current = null
    }
  }
  async function originateStudy(kind: StudyOperationKind, request: StudyOperationRequest, attempt: { current: string | null }) {
    const api = getDesktopBridge()
    if (!api) return
    await perform("study-operation", async () => {
      setReport(null)
      attempt.current ??= crypto.randomUUID()
      const submissionId = attempt.current
      let submission = studySubmissions.current.get(submissionId)
      if (!submission) {
        const binding = (kind === "weekday" || kind === "technical") && handoffBinding.current ? structuredClone(handoffBinding.current) : null
        submission = createStudySubmission(submissionId, kind, request, binding ? { conversation_id: binding.conversation_id, turn_id: binding.turn_id, handoff_id: binding.id } : kind === "fx-stock" ? followup : null)
        studySubmissions.current.set(submissionId, submission)
        submittedBindings.current.set(submissionId, binding)
        setPendingRegistrations(current => [...current.filter(item => item.submission_id !== submissionId), submission!])
      }
      try {
        if (!submission.operation_id) {
          const prepared = await unwrapDesktop(api.prepare_study_operation({ submission_id: submission.submission_id, kind: submission.kind, request: submission.request, origin: submission.origin }))
          submission = acceptStudyOperation(submission, prepared)
          studySubmissions.current.set(submissionId, submission)
          setPendingRegistrations(current => current.filter(item => item.submission_id !== submissionId))
          rememberOperation(prepared, true)
        }
        const result = await unwrapDesktop(api.execute_study_operation({ operation_id: submission.operation_id! }))
        studySubmissions.current.set(submissionId, acceptStudyOperation(submission, result))
        rememberOperation(result, true); showOperation(result)
        if (operationReport(result)) {
          attempt.current = null
          clearStudyAttempts(submissionId)
          if (kind === "fx-stock") setFollowup(null)
        }
        onNavigate("history")
        await reloadAfterWrite()
        try { await loadOperations(0) } catch { setRefreshWarning("Study outcome retained, but operation discovery could not refresh. Known receipts remain available.") }
      } catch (failure) {
        setError(`Study outcome is unknown. Retry the unchanged submission or check History; do not create a replacement operation to recover it. ${desktopError(failure)}`)
        onNavigate("history")
      }
    })
  }
  function retainSnapshot(snapshot: Snapshot) {
    setWorkspace(current => current ? { ...current, snapshots: [snapshot, ...current.snapshots.filter(item => item.snapshot_id !== snapshot.snapshot_id)].slice(0, 100) } : current)
  }
  function selectSnapshot(id: string, snapshot?: Snapshot) {
    if (id === snapshotId) return
    runAttempt.current = null; technicalAttempt.current = null; setFormError("")
    const selected = snapshot ?? workspace?.snapshots.find(item => item.snapshot_id === id)
    setSelected(selected ?? null)
    if (!selected) { setParameters(current => ({ ...current, start: "", split: "", as_of: "" })); return }
    const end = new Date(`${selected.end_exclusive}T00:00:00Z`)
    end.setUTCDate(end.getUTCDate() - 1)
    setParameters(current => ({ ...current, start: selected.start, split: "", as_of: end.toISOString().slice(0, 10) }))
  }
  function prepareStudy(snapshot: Snapshot, range?: AssetRange) {
    handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "manual-source" })
    setFollowup(null)
    selectSnapshot(snapshot.snapshot_id, snapshot)
    if (range) {
      runAttempt.current = null; technicalAttempt.current = null
      setParameters(current => ({ ...current, ...range, split: "" }))
      setDescriptive(false); setFormError("")
    }
    setStudyMode("new")
    if (!range) onNavigate("study")
  }
  function updateCapture(key: keyof typeof capture, value: string) {
    if (capture[key] === value) return
    captureAttempt.current = null; setFormError(""); setCapture(current => ({ ...current, [key]: value }))
  }
  function updateParameter(key: keyof typeof parameters, value: string) { runAttempt.current = null; technicalAttempt.current = null; setFormError(""); setParameters(current => ({ ...current, [key]: value })) }
  function updateTechnical(key: keyof typeof technical, value: string) { technicalAttempt.current = null; setFormError(""); setTechnical(current => ({ ...current, [key]: value })) }
  function updateCatchUp(draft: CatchUpDraft) { catchUpAttempt.current = null; setFormError(""); setCatchUp(draft) }
  function updateDisclosure(update: (draft: DisclosureDraft) => DisclosureDraft) { disclosureAttempt.current = null; setFormError(""); setDisclosure(update) }
  function updateFxStock(draft: FxStockDraft) { fxStockAttempt.current = null; setFormError(""); setFxStock(draft) }
  function chooseStudyMode(mode: StudyFormMode) {
    setFollowup(null)
    fxStockAttempt.current = null
    handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "manual-mode" })
    setStudyMode(mode)
    setFormError("")
  }
  function chooseStudy(study: StoredStudy | undefined) { reviewAttempt.current = null; setStudyId(study?.run_id ?? ""); setReviewConsent(false); setFormError("") }

  function retainConversationResult(attemptId: string, kind: StudyKind, submittedSnapshot: string, submittedParameters: ReturnType<typeof freezeWeekdayParameters>, result: ResearchReport) {
    const binding = submittedBindings.current.get(attemptId)
    submittedBindings.current.delete(attemptId)
    if (!binding) return
    const retained = retainStudyResult(emittedResults.current, buildStudyResult(binding, kind, submittedSnapshot, submittedParameters, result))
    emittedResults.current = retained.retained
    handoffBinding.current = handoffAfterResult(handoffBinding.current, binding.id)
    if (retained.emit) onStudyResult(retained.emit)
  }

  async function capturePrices(event: FormEvent) {
    event.preventDefault()
    if (!validDate(capture.start) || !validDate(capture.end) || capture.start >= capture.end) { setFormError("Choose a valid start date before the exclusive end date."); return }
    const api = getDesktopBridge()
    if (!api) return
    setFormError("")
    await perform("capture", async () => {
      captureAttempt.current ??= crypto.randomUUID()
      const { snapshot } = await unwrapDesktop(api.capture_prices({ attempt_id: captureAttempt.current, ...capture }))
      captureAttempt.current = null; retainSnapshot(snapshot)
      setNotice(`${snapshot.symbol}: ${snapshot.row_count} rows retained. ${snapshot.rejected ? "The capture was rejected and cannot be used directly in a study." : "Select Use in study to prepare an analysis."}`)
      await reloadAfterWrite()
    })
  }
  async function quarantinePrices(event: FormEvent) {
    event.preventDefault()
    const source = workspace?.snapshots.find(item => item.snapshot_id === quarantineId)
    if (!source?.quarantine_available || !quarantineConsent) return
    const api = getDesktopBridge()
    if (!api) return
    await perform("quarantine", async () => {
      quarantineAttempt.current ??= crypto.randomUUID()
      const { snapshot } = await unwrapDesktop(api.quarantine_prices({ attempt_id: quarantineAttempt.current, snapshot_id: source.snapshot_id }))
      handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "manual-source" })
      quarantineAttempt.current = null; quarantineParent.current = null; retainSnapshot(snapshot); selectSnapshot(snapshot.snapshot_id, snapshot)
      setQuarantineId(""); setQuarantineConsent(false)
      setNotice(`${snapshot.symbol}: derivative retained without missing OHLC rows. The original capture and source warnings remain. It is selected for a new weekday study.`)
      await reloadAfterWrite()
    })
  }
  async function startWeekday(event: FormEvent) {
    event.preventDefault()
    const source = selected
    const { start, split, as_of, per_side_cost_bps: cost } = parameters
    if (!source || source.rejected) { setFormError("Select an accepted price snapshot."); return }
    if (![start, split, as_of].every(validDate) || !(start < split && split <= as_of)) { setFormError("Dates must follow: study start < sample split ≤ analysis cutoff."); return }
    if (start < source.start || as_of >= source.end_exclusive) { setFormError("Keep study dates within the selected snapshot’s retained interval."); return }
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(cost) || BigInt(cost.split(".")[0] || "0") >= 10000n) { setFormError("Enter a decimal cost of at least 0 and less than 10,000 basis points, such as 12.5."); return }
    const api = getDesktopBridge()
    if (!api) return
    setFormError("")
    await originateStudy("weekday", { snapshot_id: snapshotId, parameters: { ...parameters }, descriptive }, runAttempt)
  }
  async function startTechnical(event: FormEvent) {
    event.preventDefault()
    const source = selected
    const { start, split, as_of } = parameters
    if (!source || source.rejected) { setFormError("Select an accepted price snapshot."); return }
    if (![start, split, as_of].every(validDate) || !(start < split && split <= as_of)) { setFormError("Dates must follow: study start < sample split ≤ analysis cutoff."); return }
    if (start < source.start || as_of >= source.end_exclusive) { setFormError("Keep study dates within the selected snapshot’s retained interval."); return }
    const horizonParts = technical.horizons.split(",").map(value => value.trim())
    const horizons = horizonParts.map(Number)
    if (horizons.length > 16 || horizonParts.some(value => !/^\d+$/.test(value)) || horizons.some((value, index) => !Number.isInteger(value) || value < 1 || value > 252 || (index > 0 && value <= horizons[index - 1]))) { setFormError("Enter 1–16 increasing, unique horizon session counts from 1 to 252, separated by commas."); return }
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(technical.high_volume_ratio) || !/[1-9]/.test(technical.high_volume_ratio)) { setFormError("Enter a positive decimal high-volume ratio, such as 1.5."); return }
    const minSample = Number(technical.min_sample), persistence = Number(technical.persistence)
    if (!/^\d+$/.test(technical.min_sample) || !Number.isSafeInteger(minSample) || minSample < 1) { setFormError("Minimum sample must be a positive whole number."); return }
    if (!/^\d+$/.test(technical.persistence) || !Number.isInteger(persistence) || persistence < 2 || persistence > 252) { setFormError("Persistence must be a whole session count from 2 to 252."); return }
    const api = getDesktopBridge()
    if (!api) return
    setFormError("")
    await originateStudy("technical", { snapshot_id: snapshotId, parameters: { start, split, as_of, indicators: technicalIndicatorDefaults, trend: technicalTrendDefaults, horizons, high_volume_ratio: technical.high_volume_ratio, min_sample: minSample, persistence }, descriptive }, technicalAttempt)
  }
  async function startCatchUp(event: FormEvent) {
    event.preventDefault()
    let request: ReturnType<typeof catchUpRequest>
    try { request = catchUpRequest(catchUp) }
    catch (failure) { setFormError(desktopError(failure)); return }
    setFormError("")
    await originateStudy("catch-up", request, catchUpAttempt)
  }
  async function startDisclosure(event: FormEvent) {
    event.preventDefault()
    let request: ReturnType<typeof disclosureStudyRequest>
    try { request = disclosureStudyRequest(disclosure, formSnapshots) }
    catch (failure) { setFormError(desktopError(failure)); return }
    setFormError("")
    await originateStudy("disclosure-reaction", request, disclosureAttempt)
  }
  async function startFxStock(event: FormEvent) {
    event.preventDefault()
    let request: ReturnType<typeof fxStockRequest>
    try { request = fxStockRequest(fxStock, formSnapshots, contextCatalog) }
    catch (failure) { setFormError(desktopError(failure)); return }
    setFormError("")
    await originateStudy("fx-stock", request, fxStockAttempt)
  }
  async function reviewScenario(event: FormEvent) {
    event.preventDefault()
    const study = workspace?.studies.find(item => item.run_id === studyId && item.kind === reviewKind)
    if (!study || (study.mode !== "strict" && !reviewConsent)) { setFormError("Select a retained study and explicitly accept its descriptive mode if required."); return }
    const api = getDesktopBridge()
    if (!api) return
    setFormError("")
    await perform("review", async () => {
      setReport(null); reviewAttempt.current ??= crypto.randomUUID()
      const result = await unwrapDesktop(api.review_scenario({ attempt_id: reviewAttempt.current, source_run_id: study.run_id, kind: study.kind, as_of: study.as_of, descriptive: study.mode !== "strict" }))
      reviewAttempt.current = null
      setReport(result); onNavigate("history"); setNotice(studyRunNotice("Review", result))
      await reloadAfterWrite()
    })
  }
  async function inspect(runId: string) {
    const api = getDesktopBridge()
    if (!api) return
    await perform("inspect", async () => { setReport(null); setReport(await unwrapDesktop(api.inspect_run(runId))); onNavigate("history"); setNotice("Run opened.") })
  }

  const applyPendingHandoff = useEffectEvent(() => {
    if (!studyHandoff || !shouldApplyStudyHandoff(studyHandoff.id, appliedHandoff.current, busy.current)) return
    setFollowup(null)
    appliedHandoff.current = studyHandoff.id
    handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "applied", handoff: structuredClone(studyHandoff) })
    runAttempt.current = null; technicalAttempt.current = null
    retainSnapshot(studyHandoff.snapshot)
    selectSnapshot(studyHandoff.snapshot.snapshot_id, studyHandoff.snapshot)
    setParameters(current => ({ ...current, split: "" }))
    setDescriptive(false)
    setStudyMode(studyFormModeForHandoff(studyHandoff))
    onNavigate("study")
    setFormError(studyHandoff.snapshot.rejected ? "This snapshot can be discussed, but a rejected source cannot originate a study." : "")
  })
  useEffect(() => { applyPendingHandoff() }, [studyHandoff, pending])
  const applyAssetAction = useEffectEvent(() => {
    if (!assetAction || appliedAssetAction.current === assetAction.id || busy.current) return
    if (page !== (assetAction.kind === "capture" ? "sources" : "study")) return
    appliedAssetAction.current = assetAction.id
    if (assetAction.kind === "capture") {
      updateCapture("symbol", `${assetAction.symbol}.IS`)
      document.querySelector<HTMLInputElement>("#source-capture input")?.focus()
    }
    else prepareStudy(assetAction.snapshot, assetAction.range)
  })
  useEffect(() => {
    const frame = requestAnimationFrame(() => applyAssetAction())
    return () => cancelAnimationFrame(frame)
  }, [assetAction, page, pending])
  const inspectRequestedRun = useEffectEvent(() => {
    if (!requestedRunId) requestedInspection.current = null
    if (requestedRunId && requestedInspection.current !== requestedRunId) {
      requestedInspection.current = requestedRunId
      inspectionQueue.current = enqueueInspection(inspectionQueue.current, requestedRunId)
    }
    if (!connected || busy.current) return
    const next = dequeueInspection(inspectionQueue.current)
    inspectionQueue.current = next.queue
    if (next.runId) void inspect(next.runId)
  })
  useEffect(() => { inspectRequestedRun() }, [requestedRunId, pending, connected])

  const disabled = !connected || pending !== null
  const loadedSnapshots = workspace?.snapshots ?? []
  const formSnapshots = selected && !loadedSnapshots.some(snapshot => snapshot.snapshot_id === snapshotId)
    ? [selected, ...loadedSnapshots]
    : loadedSnapshots
  const selectedStudy = workspace?.studies.find(item => item.run_id === studyId && item.kind === reviewKind)
  const quarantineSource = workspace?.snapshots.find(item => item.snapshot_id === quarantineId)
  const studies = workspace?.studies.filter(item => item.kind === reviewKind) ?? []
  const runs = workspace?.runs.filter(run => `${run.run_id} ${run.kind ?? "weekday"} ${run.state} ${run.assessment ?? ""}`.toLowerCase().includes(filter.toLowerCase())) ?? []
  const nextContextOffset = contextCatalog.next_offset
  const contextMore = nextContextOffset == null ? null : <div className="form-actions"><button type="button" className="secondary-button" disabled={disabled || contextLoading} onClick={() => void refreshContext(nextContextOffset)}>Show more saved sources</button></div>

  return <div className={page === "workspace" ? "research-panel workspace-settings" : "research-panel"}>
    {page !== "workspace" && <div className="panel-toolbar">{page === "sources" && <nav className="source-links" aria-label="Source sections"><a href="#source-library">Saved prices</a><a href="#source-capture">Capture prices</a><a href="#research-context">Research context</a></nav>}<button className="secondary-button" onClick={() => void refresh()} disabled={disabled}><RefreshCw size={14} aria-hidden="true" />{pending === "workspace" ? "Refreshing…" : "Refresh"}</button></div>}
    {error && <div className="notice is-error" role="alert">{error}<p>Interrupted? Retry without changing the form.</p></div>}
    {notice && <div className="notice is-success" role="status"><Check size={16} aria-hidden="true" />{notice}</div>}
    {refreshWarning && <div className="notice is-warning" role="status">{refreshWarning}</div>}
    {pending && <p role="status" className="operation-status">{pending === "capture" ? "Acquiring and validating provider data…" : pending === "quarantine" ? "Creating the explicitly requested derivative…" : pending === "inspect" ? "Verifying the saved report and lifecycle…" : pending === "workspace" ? "Reading local records…" : "Executing the registered financial workflow…"}</p>}

    {page === "sources" && <>

      <section id="source-library" className="surface"><div className="section-heading"><div><h2>Retained price snapshots</h2></div><span className="status-badge">{workspace?.snapshots.length ?? 0} loaded</span></div>
        {!workspace?.snapshots.length ? <Empty title="No price snapshots yet">Choose a symbol and date range in Capture prices.</Empty> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Instrument / source</th><th>Retained interval</th><th>Rows</th><th>Capture status</th><th><span className="screen-reader-only">Actions</span></th></tr></thead><tbody>{workspace.snapshots.map(snapshot => <tr key={snapshot.snapshot_id}><td><strong>{snapshot.symbol}</strong><small className="source-id" title={snapshot.snapshot_id}>{shortId(snapshot.snapshot_id)} · {snapshot.provider ?? "source unspecified"}</small><details><summary>Source details</summary><dl><dt>Snapshot</dt><dd className="source-id">{snapshot.snapshot_id}</dd><dt>Captured</dt><dd>{snapshot.fetched_at ?? "Not recorded"}</dd><dt>Source</dt><dd>{snapshot.source ?? "Not recorded"}</dd>{snapshot.parent_snapshot_id && <><dt>Parent</dt><dd className="source-id">{snapshot.parent_snapshot_id}</dd></>}</dl><ul>{snapshot.diagnostics.map((item, index) => <li key={index}>{item.code} · {item.severity}{item.session_date ? ` · ${item.session_date}` : ""}</li>)}</ul></details></td><td>{snapshot.start}<small>to {snapshot.end_exclusive} · exclusive</small></td><td>{snapshot.row_count}</td><td><span className={`status-badge ${snapshot.rejected ? "is-error" : "is-connected"}`}>{snapshot.rejected ? "Rejected" : snapshot.parent_snapshot_id ? "Derivative retained" : "Retained"}</span></td><td><button className="text-button" onClick={() => onDiscuss(snapshotEvidence(snapshot))}>Discuss</button>{snapshot.quarantine_available ? <button className="text-button" disabled={disabled} onClick={() => { setQuarantineId(snapshot.snapshot_id); setQuarantineConsent(false); if (quarantineParent.current !== snapshot.snapshot_id) { quarantineAttempt.current = null; quarantineParent.current = snapshot.snapshot_id } }}>Exclude missing OHLC rows</button> : <button className="text-button" disabled={disabled || snapshot.rejected} onClick={() => prepareStudy(snapshot)}>Use in study <ArrowRight size={14} aria-hidden="true" /></button>}</td></tr>)}</tbody></table></div>}
      </section>
      <section id="source-capture" className="surface"><div className="section-heading"><div><h2>Capture price history</h2></div><Database size={22} aria-hidden="true" /></div>
        <form onSubmit={capturePrices}><fieldset disabled={disabled}><div className="form-grid"><Field label="BIST symbol" hint="Yahoo market alias. Use XU100.IS for the BIST 100 index."><input required maxLength={15} pattern="[A-Z0-9]{2,12}\.IS" placeholder="THYAO.IS" value={capture.symbol} onChange={event => updateCapture("symbol", event.target.value.toUpperCase())} /></Field><Field label="Start date"><input required type="date" value={capture.start} onChange={event => updateCapture("start", event.target.value)} /></Field><Field label="End date · exclusive"><input required type="date" value={capture.end} onChange={event => updateCapture("end", event.target.value)} /></Field></div>{formError && <p className="inline-error" role="alert">{formError}</p>}<div className="form-actions"><button className="action-button" type="submit">{pending === "capture" ? "Capturing…" : "Capture prices"}<ArrowRight size={16} aria-hidden="true" /></button></div></fieldset></form>
      </section>
      {quarantineSource && <section className="surface" aria-labelledby="quarantine-title"><h2 id="quarantine-title">Create an explicit derivative</h2><p>{quarantineSource.symbol} · {shortId(quarantineSource.snapshot_id)}. Only rows rejected for missing OHLC values are excluded. No values are filled or estimated. The original capture remains unchanged, with its warnings and provenance retained.</p><form onSubmit={quarantinePrices}><fieldset disabled={disabled}><label className="consent-field"><input type="checkbox" checked={quarantineConsent} onChange={event => setQuarantineConsent(event.target.checked)} /><span>I explicitly request a derivative excluding missing OHLC rows.<small>This does not certify historical source eligibility or remove missing-session warnings.</small></span></label><div className="form-actions"><button type="button" className="secondary-button" onClick={() => { setQuarantineId(""); setQuarantineConsent(false) }}>Cancel</button><button className="action-button" type="submit" disabled={!quarantineConsent}>Create derivative</button></div></fieldset></form></section>}
      <ResearchContextSources catalog={contextCatalog} connected={connected} loading={contextLoading} error={contextError} onSaved={rememberContext} onRefresh={() => void refreshContext()} />
      {contextMore}
    </>}

    {page === "study" && <>

      <div className="mode-choice study-picker" role="group" aria-label="Study operation"><button className={studyMode === "new" ? "is-active" : ""} aria-pressed={studyMode === "new"} onClick={() => chooseStudyMode("new")}>New weekday calculation</button><button className={studyMode === "technical" ? "is-active" : ""} aria-pressed={studyMode === "technical"} onClick={() => chooseStudyMode("technical")}>New technical calculation</button><button className={studyMode === "catch-up" ? "is-active" : ""} aria-pressed={studyMode === "catch-up"} onClick={() => chooseStudyMode("catch-up")}>New catch-up calculation</button><button className={studyMode === "disclosure-reaction" ? "is-active" : ""} aria-pressed={studyMode === "disclosure-reaction"} onClick={() => chooseStudyMode("disclosure-reaction")}>New disclosure reaction</button><button className={studyMode === "fx-stock" ? "is-active" : ""} aria-pressed={studyMode === "fx-stock"} onClick={() => chooseStudyMode("fx-stock")}>New FX and stock calculation</button><button className={studyMode === "review" ? "is-active" : ""} aria-pressed={studyMode === "review"} onClick={() => chooseStudyMode("review")}>Review retained calculation</button></div>
      {studyMode === "new" ? <section className="surface"><div className="section-heading"><div><h2>Weekday pattern study</h2><p>Monday–Wednesday declines → Thursday–Friday outcomes</p></div><FileText size={22} aria-hidden="true" /></div>
        <form onSubmit={startWeekday}><fieldset disabled={disabled}><Field label="Price snapshot"><select required value={snapshotId} onChange={event => { handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "manual-source" }); selectSnapshot(event.target.value) }}><option value="">Select a retained source</option>{formSnapshots.map(snapshot => <option key={snapshot.snapshot_id} value={snapshot.snapshot_id} disabled={snapshot.rejected}>{snapshot.symbol} · {snapshot.start} — {snapshot.end_exclusive} · {shortId(snapshot.snapshot_id)}{snapshot.rejected ? " · rejected" : ""}</option>)}</select></Field>
          {!formSnapshots.some(item => !item.rejected) && <p className="notice">No accepted snapshot. <button className="text-button" type="button" onClick={() => onNavigate("sources")}>Capture a source first</button></p>}
          <div className="form-grid"><Field label="Study start"><input required type="date" value={parameters.start} onChange={event => updateParameter("start", event.target.value)} /></Field><Field label="Out-of-sample start" hint="The sample split is explicit"><input required type="date" value={parameters.split} onChange={event => updateParameter("split", event.target.value)} /></Field><Field label="Analysis cutoff"><input required type="date" value={parameters.as_of} onChange={event => updateParameter("as_of", event.target.value)} /></Field><Field label="Cost per side · bps" hint="Hypothetical close-cost sensitivity"><input required type="text" inputMode="decimal" maxLength={64} value={parameters.per_side_cost_bps} onChange={event => updateParameter("per_side_cost_bps", event.target.value)} /></Field></div>
          <label className="consent-field"><input type="checkbox" checked={descriptive} onChange={event => { runAttempt.current = null; technicalAttempt.current = null; setDescriptive(event.target.checked) }} /><span>Allow descriptive analysis<small>Use the retained data vintage without certifying it was available at the historical cutoff. Strict quality checks still apply.</small></span></label>
          {formError && <p className="inline-error" role="alert">{formError}</p>}<div className="form-actions"><button className="action-button" type="submit" disabled={!selected || selected.rejected}>{pending === "start" ? "Running…" : "Run weekday study"}<ArrowRight size={16} aria-hidden="true" /></button></div>
        </fieldset></form>
      </section> : studyMode === "technical" ? <section className="surface"><div className="section-heading"><div><h2>Technical event study</h2><p>22 event families · Bollinger, RSI, KAMA, Supertrend, cloud, support/resistance</p></div><FileText size={22} aria-hidden="true" /></div>
        <form onSubmit={startTechnical}><fieldset disabled={disabled}><Field label="Price snapshot"><select required value={snapshotId} onChange={event => { handoffBinding.current = nextHandoffBinding(handoffBinding.current, { type: "manual-source" }); selectSnapshot(event.target.value) }}><option value="">Select a retained source</option>{formSnapshots.map(snapshot => <option key={snapshot.snapshot_id} value={snapshot.snapshot_id} disabled={snapshot.rejected}>{snapshot.symbol} · {snapshot.start} — {snapshot.end_exclusive} · {shortId(snapshot.snapshot_id)}{snapshot.rejected ? " · rejected" : ""}</option>)}</select></Field>
          {!formSnapshots.some(item => !item.rejected) && <p className="notice">No accepted snapshot. <button className="text-button" type="button" onClick={() => onNavigate("sources")}>Capture a source first</button></p>}
          {selected && <p className="field-hint">Retained interval: {selected.start} through {selected.end_exclusive} exclusive. Earlier retained rows provide indicator warm-up; missing sessions and unavailable features remain visible in the result.</p>}
          <div className="form-grid"><Field label="Study start"><input required type="date" min={selected?.start} value={parameters.start} onChange={event => updateParameter("start", event.target.value)} /></Field><Field label="Out-of-sample start" hint="In-sample outcomes are censored at the split"><input required type="date" min={parameters.start || selected?.start} max={parameters.as_of || undefined} value={parameters.split} onChange={event => updateParameter("split", event.target.value)} /></Field><Field label="Analysis cutoff"><input required type="date" min={parameters.split || selected?.start} value={parameters.as_of} onChange={event => updateParameter("as_of", event.target.value)} /></Field></div>
          <div className="form-grid"><Field label="Forward horizons · sessions" hint="1–16 increasing unique values, each 1–252"><input required type="text" maxLength={100} value={technical.horizons} onChange={event => updateTechnical("horizons", event.target.value)} /></Field><Field label="High-volume ratio" hint="Relative to prior volume-period average"><input required type="text" inputMode="decimal" maxLength={64} value={technical.high_volume_ratio} onChange={event => updateTechnical("high_volume_ratio", event.target.value)} /></Field><Field label="Minimum sample" hint="Flag smaller completed-outcome samples"><input required type="text" inputMode="numeric" maxLength={15} value={technical.min_sample} onChange={event => updateTechnical("min_sample", event.target.value)} /></Field><Field label="KAMA persistence · sessions" hint="Consecutive slopes, from 2 to 252"><input required type="text" inputMode="numeric" maxLength={3} value={technical.persistence} onChange={event => updateTechnical("persistence", event.target.value)} /></Field></div>
          <details><summary>Fixed indicator and trend parameters</summary><p>These explicit core configuration values are submitted with the study. Periods count scheduled sessions.</p><dl className="detail-grid"><div><dt>Bollinger / RSI</dt><dd>Bollinger period 20, multiplier 2; RSI period 14.</dd></div><div><dt>Supertrend / volume</dt><dd>ATR period 10, Supertrend multiplier 3; volume period 20.</dd></div><div><dt>Cloud</dt><dd>Conversion 9, base 26, span 52, shift 26.</dd></div><div><dt>Trend averages</dt><dd>SMA 20 / 50 / 200; EMA 12 / 26.</dd></div><div><dt>KAMA / MACD</dt><dd>KAMA period 10, fast 2, slow 30; MACD fast 12, slow 26, signal 9.</dd></div><div><dt>Confirmed pivots</dt><dd>Left 3, right 3. Events use the confirmation date.</dd></div></dl></details>
          <label className="consent-field"><input type="checkbox" checked={descriptive} onChange={event => { runAttempt.current = null; technicalAttempt.current = null; setDescriptive(event.target.checked) }} /><span>Allow descriptive analysis<small>Use the retained data vintage without certifying it was available at the historical cutoff. Strict quality checks still apply.</small></span></label>
          {formError && <p className="inline-error" role="alert">{formError}</p>}<div className="form-actions"><button className="action-button" type="submit" disabled={!selected || selected.rejected}>{pending === "technical" ? "Running…" : "Run technical study"}<ArrowRight size={16} aria-hidden="true" /></button></div>
        </fieldset></form>
      </section> : studyMode === "catch-up" ? <CatchUpStudy snapshots={formSnapshots} draft={catchUp} disabled={disabled} pending={pending === "study-operation"} error={formError} onChange={updateCatchUp} onSubmit={startCatchUp} onOpenSources={() => onNavigate("sources")} /> : studyMode === "disclosure-reaction" ? <DisclosureStudy snapshots={formSnapshots} draft={disclosure} connected={connected} disabled={disabled} pending={pending === "study-operation"} error={formError} onChange={updateDisclosure} onSubmit={startDisclosure} onOpenSources={() => onNavigate("sources")} /> : studyMode === "fx-stock" ? <>{followup && <div className="notice" role="status">Linked follow-up for run {shortId(followup.follow_up.parent_run_id)} · closing review {shortId(followup.follow_up.parent_review_id)}. Select sources and explicitly enter changed inputs. The parent stays closed.<button type="button" className="text-button" disabled={disabled} onClick={() => { setFollowup(null); fxStockAttempt.current = null }}>Cancel follow-up link</button></div>}<FxStockStudy snapshots={formSnapshots} catalog={contextCatalog} draft={fxStock} disabled={disabled} pending={pending === "study-operation"} loading={contextLoading} catalogError={contextError} error={formError} onChange={updateFxStock} onRefresh={() => void refreshContext()} onSubmit={startFxStock} onOpenSources={openContextSources} />{contextMore}</> : <section className="surface"><div className="section-heading"><div><h2>Registered scenario review</h2></div><ShieldCheck size={22} aria-hidden="true" /></div>
        <form onSubmit={reviewScenario}><fieldset disabled={disabled}><Field label="Research scenario"><select value={reviewKind} onChange={event => { setReviewKind(event.target.value as ScenarioKind); chooseStudy(undefined) }}>{scenarios.map(item => <option key={item.kind} value={item.kind}>{item.title}</option>)}</select></Field><p className="field-hint">{scenarios.find(item => item.kind === reviewKind)?.detail}</p>
          <Field label="Saved calculation"><select required value={studyId} onChange={event => chooseStudy(workspace?.studies.find(item => item.run_id === event.target.value))}><option value="">Select a retained calculation</option>{studies.map(study => <option key={study.run_id} value={study.run_id}>{study.symbol} · {study.as_of} · {shortId(study.run_id)}</option>)}</select></Field>
          {!studies.length && <div className="notice">No retained {titleFor(reviewKind).toLowerCase()} calculation.</div>}
          {selectedStudy && <div className="review-summary"><span>Source cutoff<strong>{selectedStudy.as_of}</strong></span><span>Pinned mode<strong>{selectedStudy.mode}</strong></span><span>Source run<strong className="source-id">{selectedStudy.run_id}</strong></span></div>}
          {selectedStudy && selectedStudy.mode !== "strict" && <label className="consent-field"><input type="checkbox" checked={reviewConsent} onChange={event => { reviewAttempt.current = null; setReviewConsent(event.target.checked) }} /><span>Accept the source’s descriptive mode<small>The exact cutoff and source assumptions are preserved. A successful review does not establish historical eligibility.</small></span></label>}
          {formError && <p className="inline-error" role="alert">{formError}</p>}<div className="form-actions"><button className="action-button" type="submit" disabled={!selectedStudy || (selectedStudy.mode !== "strict" && !reviewConsent)}>{pending === "review" ? "Reviewing…" : "Run registered review"}<ArrowRight size={16} aria-hidden="true" /></button></div>
        </fieldset></form>
      </section>}
    </>}

    {page === "history" && <>
      <section className="surface"><div className="section-heading"><div><h2>Research runs</h2></div><Field label="Filter loaded runs"><input type="search" placeholder="Scenario, state or run ID" value={filter} onChange={event => setFilter(event.target.value)} /></Field></div>
        {!workspace?.runs.length ? <Empty title="No research runs yet">Saved studies and reviews appear here.</Empty> : !runs.length ? <div className="empty-state"><h3>No matching loaded runs</h3><p>Change the filter to search the currently loaded records.</p></div> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Research</th><th>Created</th><th>Harness state</th><th>Assessment</th><th><span className="screen-reader-only">Actions</span></th></tr></thead><tbody>{runs.map(run => <tr key={run.run_id} aria-selected={report?.view.run.run_id === run.run_id}><td><strong>{titleFor(run.kind)}</strong><small className="source-id" title={run.run_id}>{shortId(run.run_id)} · {run.policy}</small></td><td><time dateTime={run.created_at}>{run.created_at.replace("T", " ").slice(0, 19)} UTC</time></td><td><span className="status-badge">{label(run.state)}</span></td><td>{run.assessment ? label(run.assessment) : "Not assessed"}</td><td><button className="text-button" onClick={() => onDiscuss(runEvidence(run.run_id, titleFor(run.kind)))}>Discuss</button><button className="text-button" disabled={disabled} onClick={() => void inspect(run.run_id)} aria-label={`Inspect run ${run.run_id}`}>Inspect <ArrowRight size={14} aria-hidden="true" /></button></td></tr>)}</tbody></table></div>}
      </section>
      <section className="surface"><div className="section-heading"><h2>Study operations</h2><span className="chat-status">Dispatch records may need reconciliation after restart.</span></div>
        {pendingRegistrations.map(submission => <div className="notice is-warning" key={submission.submission_id}><span>Registration acknowledgement unavailable · submission {submission.submission_id}</span><button className="text-button" disabled={disabled} onClick={() => void originateStudy(submission.kind, submission.request, { current: submission.submission_id })}>Recover submission</button></div>)}
        {!operations.length ? <p>No operations loaded.</p> : <div className="table-wrap"><table className="data-table"><thead><tr><th>Operation / source</th><th>Saved inputs</th><th>Outcome</th><th>Recovery</th></tr></thead><tbody>{operations.map(view => {
          const operation = view.operation
          const runId = !operationReceiptMismatch(view) ? view.run?.run_id ?? null : null
          const { parameters: inputs } = operation.request
          return <tr key={operation.operation_id}><td><strong>{studyOperationTitles[operation.kind]}</strong><small className="source-id" title={operation.operation_id}>{shortId(operation.operation_id)}</small>{operationSnapshotIds(operation.request).map((id, index) => {
            const snapshot = loadedSnapshots.find(item => item.snapshot_id === id)
            const role = operation.kind === "disclosure-reaction" ? `${index === 0 ? "Stock" : index === 1 ? "Index" : "Peer"} · ` : ""
            return <div key={id}><small className="source-id" title={id}>{role}{snapshot?.symbol ?? "Source"} · {shortId(id)}</small><button className="text-button" aria-label={"snapshot_ids" in operation.request ? `Discuss source ${snapshot?.symbol ?? shortId(id)}` : undefined} onClick={() => {
              if (snapshot) onDiscuss(snapshotEvidence(snapshot)); else setError("The source is not in the loaded snapshot list. Refresh Sources to locate it.")
            }}>Discuss source</button></div>
          })}</td><td>{"start" in inputs ? <>{inputs.start} — {inputs.as_of}{"split" in inputs && <small>Split: {inputs.split ?? "None"}</small>}</> : <>Cutoff {inputs.as_of}</>}<small>{operation.request.descriptive ? "Descriptive" : "Strict"}</small>{"reference" in inputs && <small>{inputs.reference === "selected_group" ? "Selected group median" : "Other peers median"} · Lag ≥ {inputs.lag_threshold}</small>}{"macro_context" in operation.request && <><small>FX context: {shortId(operation.request.macro_context.digest)}</small>{operation.request.macro_bundle && <small>Macro bundle: {shortId(operation.request.macro_bundle.digest)}</small>}{operation.request.context_selection && <small>Observed claims: {shortId(operation.request.context_selection.digest)}</small>}</>}{"disclosure_refs" in operation.request && <small>{operation.request.disclosure_refs.length} disclosure(s) · {operation.request.issuer_evidence.length} issuer attachment(s)</small>}<details><summary>Exact submitted request</summary><pre>{JSON.stringify(operation.request, null, 2)}</pre><small>Submission: {operation.submission_id}</small><small>Workflow attempt: {operation.attempt_id}</small>{operation.origin && "follow_up" in operation.origin && <p>Parent run: {operation.origin.follow_up.parent_run_id}<br />Closing review: {operation.origin.follow_up.parent_review_id}<br /><button type="button" className="text-button" disabled={disabled} onClick={() => { if (operation.origin && "follow_up" in operation.origin) void inspect(operation.origin.follow_up.parent_run_id) }}>Open parent report</button></p>}</details></td><td>{operationLabel(view)}{view.financial_receipt && <small className="source-id" title={view.financial_receipt.run_id}>Financial receipt: {shortId(view.financial_receipt.run_id)}</small>}{view.error && <small>{view.error.message}</small>}</td><td><button className="text-button" disabled={disabled} onClick={() => void reconcileOperation(view, false)}>Check status</button>{canResumeOperation(view) && <button className="text-button" disabled={disabled} onClick={() => void reconcileOperation(view, true)}>Resume study</button>}{runId && <button className="text-button" disabled={disabled} onClick={() => void inspect(runId)}>Open report</button>}</td></tr>
        })}</tbody></table></div>}
        <div className="form-actions"><button className="secondary-button" disabled={disabled || operationOffset === 0} onClick={() => void perform("workspace", async () => { await loadOperations(Math.max(0, operationOffset - 20)) })}>Previous</button><button className="secondary-button" disabled={disabled || nextOperationOffset === null} onClick={() => void perform("workspace", async () => { if (nextOperationOffset !== null) await loadOperations(nextOperationOffset) })}>Next</button></div>
      </section>

      {report && <RunInspector report={report} reference={inspector} followupDisabled={disabled} onFollowup={origin => {
        if (busy.current) return
        handoffBinding.current = null
        fxStockAttempt.current = null
        setFollowup(structuredClone(origin))
        setFxStock({ ...initialFxStockDraft, minimumPairs: "" })
        setStudyMode("fx-stock")
        setFormError("")
        onNavigate("study")
      }} onDiscuss={() => onDiscuss(runEvidence(report.view.run.run_id, "Research run"))} onClosed={closed => {
        const id = closed.view.run.run_id
        setReport(current => current?.view.run.run_id === id ? closed : current)
        setWorkspace(current => current && {
          ...current, runs: current.runs.map(run => run.run_id === id ? { ...run, state: closed.view.run.state } : run),
        })
      }} />}
    </>}

    {page === "workspace" && <>

      <LocalModelSettingsPanel />
      <section className="surface"><div className="section-heading"><h2>Local workspace</h2><button className="secondary-button" onClick={() => void refresh()} disabled={disabled}><RefreshCw size={14} aria-hidden="true" />Refresh</button></div><dl className="detail-grid"><div><dt>Connection</dt><dd className={`research-runtime ${connected ? "is-connected" : ""}`}><span />{connected ? "Connected" : "Native app required"}</dd></div><div><dt>Storage</dt><dd>{workspace?.runtime.local ? "SQLite · local artifacts" : "Unavailable"}</dd></div></dl></section>
      <section className="surface"><div className="section-heading"><h2>External clients</h2><button className="secondary-button" disabled={!clientConfig} onClick={() => {
        if (!clientConfig) return
        void navigator.clipboard.writeText(JSON.stringify({mcpServers: {harns: {command: clientConfig.command, args: clientConfig.args}}}, null, 2)).then(() => setCopiedConfig(true)).catch(() => setError("Copy failed. Expand the server configuration to select it manually."))
      }}>{copiedConfig ? "Copied" : "Copy server configuration"}</button></div>
        <p>{clientConfig ? `${clientConfig.tools.length} tools available through MCP` : "Open the native app to view its MCP configuration."}</p>
        {clientConfig && <details><summary>Server configuration</summary><pre>{JSON.stringify({command: clientConfig.command, args: clientConfig.args}, null, 2)}</pre></details>}
      </section>
    </>}
  </div>
}

function RunInspector({ report, reference, onDiscuss, onClosed, onFollowup, followupDisabled }: {
  report: ResearchReport
  reference: RefObject<HTMLElement | null>
  onDiscuss: () => void
  onClosed: (report: ResearchReport) => void
  followupDisabled: boolean
  onFollowup: (origin: StudyFollowupOrigin) => void
}) {
  const { view } = report
  const result = view.result
  const assessment = text(view.run.assessment) ?? text(result?.assessment)
  const analyticalState = view.analytical_state ?? text(result?.analytical_state)
  const blocks = list(result?.blocked_reasons)
  const warnings = list(result?.warnings)
  const evidence = Array.isArray(view.committed_evidence) ? view.committed_evidence.length : 0
  const source = object(view.source_run)
  const financialRunId = text(source?.run_id)
  const reportDigest = text(object(source?.report)?.digest)
  const policy = text(object(view.run.policy)?.name)
  const scenario = text(object(view.request)?.kind)
  const supportsMeasurements = policy === "weekday_analysis" || policy === "technical_analysis"
    || scenario === "weekday" || scenario === "technical-events"
  const evidencePolicy = studyEvidencePolicy(view)
  const transcript = object(view.transcript)
  const receipts = Array.isArray(transcript?.receipts) ? transcript.receipts.map(object).filter(item => item !== null) : []
  return <section className="inspector" ref={reference} tabIndex={-1} aria-labelledby="inspector-title">
    <div className="section-heading"><div><h2 id="inspector-title">Run details</h2><button className="text-button" onClick={onDiscuss}>Discuss result</button><p className="source-id">{view.run.run_id}</p></div><span className="status-badge">{label(view.run.state)}</span></div>
    <div className="stat-strip"><div><span>Financial assessment</span><strong>{assessment ? label(assessment) : "Not assessed"}</strong></div><div><span>Analytical state</span><strong>{analyticalState ?? "Not available"}</strong></div>{!evidencePolicy && <div><span>Committed evidence</span><strong>{evidence}</strong></div>}</div>
    <div className="notice">{view.run.state === "HUMAN_REVIEW_PENDING" && "Human review pending. "}Historical source eligibility: {view.point_in_time_eligible === true ? "confirmed" : "not established"}.</div>
    {evidencePolicy && financialRunId && reportDigest && <RetainedStudyEvidence
      key={`${view.run.run_id}:${financialRunId}:${reportDigest}`}
      runId={view.run.run_id}
      policyId={evidencePolicy.evidencePolicyId}
      financialRunId={financialRunId}
      reportDigest={reportDigest}
      closingReviewId={report.events.find(event => event.command.target === "CLOSED")?.command.attempt_id}
      onClosed={onClosed}
    />}
    {evidencePolicy?.followup && view.run.state === "CLOSED" && <StudyFollowupLink key={view.run.run_id} report={report} disabled={followupDisabled} onFollowup={onFollowup} />}
    {supportsMeasurements && <RetainedMeasurements
      key={`${view.run.run_id}:${view.run.state}:${reportDigest}`}
      runId={view.run.run_id}
      reportDigest={reportDigest}
    />}
    <div className="run-layout"><section className="surface"><h3>Lifecycle</h3><ol className="lifecycle-list">{report.events.map((event, index) => <li key={`${event.command.target}-${index}`} className={event.command.skip_reason ? "is-skipped" : ""}><span className="event-number">{index + 1}</span><div><strong>{label(event.command.target)}</strong><small>{event.command.skip_reason ? `Skipped · ${event.command.skip_reason}` : `${label(event.before.state)} → ${label(event.after.state)}`}</small><time dateTime={event.command.at}>{event.command.at}</time></div></li>)}</ol>{!report.events.length && <p>No lifecycle transitions are retained.</p>}{receipts.length > 0 && <><h4>Tool receipts</h4><ol className="lifecycle-list">{receipts.map((receipt, index) => <li key={index}><span className="event-number">{index + 1}</span><div><strong>{text(receipt.tool) ?? "Unnamed tool"}</strong><small>{text(receipt.gate) ?? "No gate returned"} · {text(receipt.reason) ?? "No reason returned"}</small></div></li>)}</ol></>}{transcript && <details><summary>Retained tool transcript</summary><pre>{JSON.stringify(transcript, null, 2)}</pre></details>}</section>
      <section className="surface"><h3>Source and quality</h3><dl className="detail-grid"><div><dt>Source run</dt><dd className="source-id">{text(source?.run_id) ?? "Not published"}</dd></div><div><dt>Data mode</dt><dd>{text(result?.mode) ?? "Not available"}</dd></div><div><dt>Verification scope</dt><dd>{text(view.verification_scope) ?? "Not available"}</dd></div></dl><h4>Blocking reasons</h4>{blocks.length ? <ul>{blocks.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p>{result ? "None returned." : "No financial result has been published."}</p>}<h4>Retained warnings</h4>{warnings.length ? <ul>{warnings.map((item, index) => <li key={index}>{item}</li>)}</ul> : <p>None returned.</p>}{result?.quality_diagnostics && <details><summary>Quality diagnostics</summary><pre>{JSON.stringify(result.quality_diagnostics, null, 2)}</pre></details>}</section>
    </div>
    <section className="surface"><div className="section-heading"><div><h3>Report</h3></div></div><iframe title="Verified retained research report" sandbox="" srcDoc={report.report_html} /></section>
  </section>
}
