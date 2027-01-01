export type ResearchHolding = { holding_id: string; symbol: string; quantity: string; acquired_on: string; unit_cost_try: string | null }
export type HoldingValuationRequest = { holding_id: string; snapshot_id: string; session: string; assume_share_basis: boolean }
export type HoldingValuation = { holding_id: string; snapshot_id: string; session: string; quantity: string; close_try: string; value_try: string; basis: string; point_in_time_eligible: false }

export type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue }
export type JsonObject = { [key: string]: JsonValue }
export type DesktopEnvelope<T> = { ok: true; data: T } | { ok: false; error: { code: string; message: string } }
export type WorkspacePage = "overview" | "sources" | "study" | "history" | "workspace"
export type ScenarioKind = "catch-up" | "weekday" | "technical-events" | "disclosure-reaction" | "fx-stock"
export type Snapshot = { snapshot_id: string; symbol: string; start: string; end_exclusive: string; row_count: number; rejected: boolean; diagnostics: { code: string; severity: string; session_date: string | null }[]; quarantine_available: boolean; parent_snapshot_id: string | null; provider: string | null; source: string | null; fetched_at: string | null; price_unit?: string | null; currency?: string | null; basis?: string | null; delivery?: "end_of_day" | "historical_daily" }
export function shiftCalendarDate(value: string, days: number): string {
  const date = new Date(`${value}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

export function inclusiveSnapshotEnd(snapshot: Snapshot): string {
  return shiftCalendarDate(snapshot.end_exclusive, -1)
}
export type Asset = { symbol: string; name: string; sector_label: string; aliases: string[]; currency: string; listing_status: "listed" | "delisted" | "unverified"; ticker_effective_on?: string | null }
export type AssetCatalog = { assets: Asset[]; selection_semantics: string; reviewed_on: string; directory_sources: string[]; listing_sync_at?: string | null; discovery_sync_at?: string | null; latest_scheduled_session?: string | null; calendar_start: string; calendar_end_exclusive: string; last_importable_date: string; symbols_with_prices: string[]; watched_symbols: string[]; saved_filters: MarketFilter[] }
export type MarketDataAccess = { twelve_data_configured: boolean; credential_store_available: boolean }
export type FxListing = { symbol: string; currency: string; name: string; latest: string | null }
export type FxCatalog = { listings: FxListing[]; fetched_at: string | null; today: string; warning: string | null }
export type FxHistory = {
  snapshot_id: string; symbol: string; currency: string; start: string; end: string
  source: string; fetched_at: string; rows: { day: string; rate: string }[]
}
export type FxReportSummary = { run_id: string; symbol: string; first_day: string; last_day: string }
export type FxReport = FxReportSummary & {
  currency: string; first_rate: string; last_rate: string; minimum: string; maximum: string
  change_percent: string; observations: number; source: string; source_url: string; limitation: string
  capture: { digest: string }
}
export type AssetWatch = { symbol: string; watched: boolean }
export type MarketFilter = { name: string; query: string; saved_prices: boolean; watchlist_only: boolean }
export type ScreenerMetric = "close" | "change_pct" | "volume"
export type ScreenerRequest = {
  session: string
  bounds: Record<ScreenerMetric, { min: string | null; max: string | null }>
}
export type ScreenerRow = Record<ScreenerMetric, string | null> & {
  symbol: string
  previous_session: string | null
  status: "available" | "no_source" | "source_unavailable" | "not_scheduled" | "missing_row"
  source: {
    snapshot_id: string
    provider: string | null
    source: string | null
    fetched_at: string | null
    basis: string | null
    calendar_origin: "retained" | "installed" | null
  } | null
}
export type ScreenerResult = { session: string; rows: ScreenerRow[] }
export type AssetStudy = { run_id: string; snapshot_id: string; kind: ScenarioKind; assessment: string | null; as_of: string }
export type AssetSources = { snapshots: Snapshot[]; studies: AssetStudy[]; snapshot_limit: number; study_scan_limit: number }
export type AssetRange = { start: string; as_of: string }
export type AssetHistoryRequest = AssetRange & { snapshot_id: string; compare_snapshot_id: string | null }
export type AssetHistoryRow = {
  date: string
  open: string | null
  high: string | null
  low: string | null
  close: string | null
  volume: string | null
  bb_lower: string | null
  bb_middle: string | null
  bb_upper: string | null
  comparison_close: string | null
}
export type AssetHistory = AssetRange & {
  snapshot: Snapshot
  comparison: Snapshot | null
  currency: string
  price_unit: string
  volume_unit: string | null
  basis: string
  calendar_id: string
  calendar_digest: string
  calendar_origin: "retained" | "installed"
  comparison_calendar_origin: "retained" | "installed" | null
  study_calendar_matches: boolean
  point_in_time_eligible: boolean
  rows: AssetHistoryRow[]
  missing_sessions: number
  comparison_missing_sessions: number | null
}
export type StoredStudy = { run_id: string; kind: ScenarioKind; symbol: string; as_of: string; mode: string }
export type StoredRun = { run_id: string; created_at: string; state: string; assessment: string | null; policy: string; kind: ScenarioKind | null }
export type Workspace = { snapshots: Snapshot[]; studies: StoredStudy[]; runs: StoredRun[]; runtime: { local: true; model_connected: boolean } }
export type WeekdayRequest = { snapshot_id: string; parameters: { start: string; split: string; as_of: string; per_side_cost_bps: string }; descriptive: boolean }
export type TechnicalParameters = {
  start: string; split: string; as_of: string
  indicators: { bb_period: number; bb_multiplier: string; rsi_period: number; atr_period: number; supertrend_multiplier: string; volume_period: number; conversion_period: number; base_period: number; span_period: number; cloud_shift: number }
  trend: { sma_periods: number[]; ema_periods: number[]; kama_period: number; kama_fast: number; kama_slow: number; macd_fast: number; macd_slow: number; macd_signal: number; pivot_left: number; pivot_right: number }
  horizons: number[]; high_volume_ratio: string; min_sample: number; persistence: number
}
export type TechnicalRequest = { snapshot_id: string; parameters: TechnicalParameters; descriptive: boolean }
export type CatchUpRequest = {
  snapshot_ids: string[]
  parameters: { start: string; split: string | null; as_of: string; lag_threshold: string; reference: "selected_group" | "other_peers" }
  descriptive: boolean
}
export type ArtifactReference = { key: string; digest: string; size: number }
export type FxStockRequest = {
  snapshot_id: string
  macro_context: ArtifactReference
  macro_bundle: ArtifactReference | null
  context_selection: ArtifactReference | null
  parameters: { start: string; as_of: string; currency: "USD" | "EUR"; minimum_pairs: number; assumed_full_close_time: string | null; assumed_half_close_time: string | null }
  descriptive: boolean
}
export type ResearchContextKind = "macro_context" | "macro_bundle" | "context_selection" | "source_manifest"
export type MacroMode = "strict" | "descriptive_assumed_latest_vintage"
type ContextReference<T extends ResearchContextKind> = { kind: T; reference: ArtifactReference; label: string; point_in_time_eligible: boolean }
export type RetainedMacroContext = ContextReference<"macro_context"> & { as_of: string; mode: MacroMode; start: string; assumed_fixing_time: string | null; observation_count: number; excluded_source_count: number; unavailable_count: number }
export type RetainedMacroBundle = ContextReference<"macro_bundle"> & { as_of: string; mode: MacroMode; start: string; fx_context_ref: ArtifactReference; available_count: number; unavailable_count: number }
export type ObservedSourceMetadata = {
  kind: "news" | "speech"; source_url: string; title: string; declared_publication_at: string | null
  speaker: string | null; channel: string | null; media_duration_seconds: string | null
}
export type ObservedSourceImport = { content_base64: string; source: ObservedSourceMetadata; retrieved_at: string | null }
export type ObservedContextRequest = {
  sources: { manifest_ref: ArtifactReference; assumed_available_at: string | null }[]
  as_of: string
  terms: string[]
  max_items: number
  max_text_bytes: number
  descriptive_observed: boolean
}
export type RetainedSourceManifest = ContextReference<"source_manifest"> & { source: ObservedSourceMetadata; declared_publication_at?: string | null; retrieved_at: string; item_count: number; approval_status: string; source_report_ref: ArtifactReference; raw_capture_ref: ArtifactReference }
export type ContextSelectionSourceAudit = {
  manifest_ref: ArtifactReference
  source_report_ref: ArtifactReference
  kind: "news" | "speech"
  approval_status: string
  point_in_time_eligible: boolean
  assumed_available_at: string | null
  item_count: number
  matched_count: number
  selected_count: number
  exclusion_reasons: string[]
  excluded_counts: Record<string, number>
  source_warnings: string[]
}
export type RetainedContextSelection = ContextReference<"context_selection"> & {
  as_of: string; mode: "strict" | "descriptive_observed"; selected_count: number; source_count: number
  eligible_source_count: number; excluded_source_count: number; strategy_e_eligible: boolean; sources: ContextSelectionSourceAudit[]
}
export type ResearchContextRecord = RetainedMacroContext | RetainedMacroBundle | RetainedSourceManifest | RetainedContextSelection
export type ResearchContextCatalog = { macro_contexts: RetainedMacroContext[]; macro_bundles: RetainedMacroBundle[]; context_selections: RetainedContextSelection[]; source_manifests: RetainedSourceManifest[]; truncated: boolean; omitted?: number; next_offset?: number | null }

export type DisclosureAssumptions = { publication_timezone: string; full_close: string; half_close: string }
export type IssuerEvidenceBinding = { disclosure_id: number; issuer_ref: string; assumed_available_at: string; manifest: ArtifactReference }
export type DisclosureReactionRequest = {
  snapshot_ids: string[]
  disclosure_refs: ArtifactReference[]
  issuer_evidence: IssuerEvidenceBinding[]
  parameters: { as_of: string; assumptions: DisclosureAssumptions | null; compare_issuer_periods: boolean }
  descriptive: boolean
}
export type RetainedDisclosure = { ref: ArtifactReference; disclosure_id: number; issuer_ref: string; title: string; published_at: string | null; reported_local_time?: string | null }
export type DisclosureCatalog = { bundles: { run_id: string; label: string; request: DisclosureReactionRequest }[]; records: RetainedDisclosure[]; truncated: boolean }
export const technicalIndicatorDefaults: TechnicalParameters["indicators"] = { bb_period: 20, bb_multiplier: "2", rsi_period: 14, atr_period: 10, supertrend_multiplier: "3", volume_period: 20, conversion_period: 9, base_period: 26, span_period: 52, cloud_shift: 26 }
export const technicalTrendDefaults: TechnicalParameters["trend"] = { sma_periods: [20, 50, 200], ema_periods: [12, 26], kama_period: 10, kama_fast: 2, kama_slow: 30, macd_fast: 12, macd_slow: 26, macd_signal: 9, pivot_left: 3, pivot_right: 3 }
export type HarnessRun = JsonObject & { run_id: string; state: string }
export type ResearchView = JsonObject & { run: HarnessRun; result: JsonObject | null; analytical_state: string | null }
export type LifecycleEvent = { command: { artifact?: ArtifactReference | null; attempt_id: string; target: string; at: string; actor_role: string; actor_id: string; skip_reason: string | null }; before: HarnessRun; after: HarnessRun }
export type ResearchReport = { view: ResearchView; report_html: string; events: LifecycleEvent[] }
export type StudyEvidenceRow = {
  evidence_id: string
  claim_id: string
  value: string | number | JsonObject
  unit: string
  period?: { start: string; end: string } | string
  horizon?: number
  sample_count: number
  source_refs: JsonObject & { report: ArtifactReference; financial_run_id: string }
  artifact_locator: string
  role: "supporting" | "contradicting" | "context"
  label?: string
}
export type StoredStudyEvidence = {
  binding: {
    run_id: string
    policy_id: string
    policy_version: string
    evidence: ArtifactReference
    selected_at: string
  }
  bundle: {
    bundle_id: string
    run_id: string
    policy_id: string
    policy_version: string
    hypothesis_id: string
    as_of: string
    evidence: StudyEvidenceRow[]
    caveats?: ({ caveat_id: string; label: string; artifact_locator: string | null } | string)[]
    required_context?: JsonObject & { warnings?: string[]; measurement_warnings?: string[] }
    proposal?: JsonObject
  }
}
export type StoredStudyInterpretation = {
  attempt_id: string
  run_id: string
  created_at: string
  model: { model_id: string; revision: string; adapter_sha256?: string }
  prompt_version: string
  schema_version: string
  request: ArtifactReference
} & ({
  state: "verified"
  interpretation: {
    summary: string
    verification: { bundle_id: string; claims?: StudyEvidenceRow[]; caveat_ids?: string[] }
    [conclusion: string]: unknown
  }
} | {
  state: "unresolved" | "rejected" | "runtime_failed"
  reason?: string
})
export type ReviewDisposition = "ACCEPT" | "REJECT" | "REQUEST_MORE_ANALYSIS"
export type StudyReviewRequest = {
  review_id: string
  run_id: string
  attempt_id: string
  previous_review_id: string | null
  disposition: ReviewDisposition
  note: string
}
export type StoredStudyReview = StudyReviewRequest & {
  reviewer: string
  at: string
  interpretation_result_digest: string
}
export type StudyReviewHistory = { reviews: StoredStudyReview[]; can_record: boolean }
export type MeasurementFilters = { family: string | null; cohort: string | null; period: string | null; horizon: number | null }
export type MeasurementSource = {
  status: "available" | "blocked" | "unavailable"
  run_id: string
  source_run_id: string | null
  snapshot_ids: string[]
  report_digest: string | null
  workflow: string | null
  symbol: string | null
  return_unit: string | null
  analytical_state: string | null
  blocked_reasons: string[]
  full_catalog_count: number
}
export type MeasurementCatalog = MeasurementSource & {
  families: { family: string; cohorts: string[] }[]
  periods: string[]
  horizons: number[]
}
export type MeasurementPage = MeasurementSource & {
  matched_count: number
  returned_count: number
  next_offset: number | null
  rows: { index: number; summary: JsonObject }[]
}
export type CapturePayload = { attempt_id: string; symbol: string; start: string; end: string }
export type MarketImport = CapturePayload & { basis: string; source: string; csv: string; authorized: boolean }
export type ChatRuntime = "ollama"
export const providerLabels = { openai: "OpenAI", anthropic: "Anthropic" } as const
export type ExternalProvider = keyof typeof providerLabels
export type ProviderSettings = {
  provider: ExternalProvider
  model: string
  credential_configured: boolean
  credential_store_available: boolean
  input_tokens: number
  output_tokens: number
}
export type RemoteStudyOptions = {
  configured: boolean
  model: string | null
  scopes: { id: string; label: string; as_of: string; descriptive: boolean }[]
}
export type ChatModelPreference = { runtime: ChatRuntime; model: string | null }
export type ChatStatus = { runtime: ChatRuntime; connected: boolean; models: string[]; error?: string }
export type ChatReply = { context?: ChatContext; message: string; model: string; tool_calls: { name: string; arguments: JsonObject; result: JsonValue }[]; cited_run_ids: string[]; unverified: boolean }
export type ChatMessage = { role: "user" | "assistant"; content: string; tools?: string[]; runs?: string[] }
export type ChatContext = { snapshot_ids: string[]; run_ids: string[] }
export type ChatConversationSummary = {
  conversation_id: string
  title: string
  created_at: string
  updated_at: string
  context: ChatContext
}
export type RemoteStudyResult = {
  title: string
  summary: string
  periods: { label: string; rows: { label: string; value: string }[] }[]
  limits: string[]
  receipt_id: string
  language: "tr" | "en"
}
export type ChatTurn = {
  study_result?: RemoteStudyResult
  routing_receipt_id?: string | null
  turn_id: string
  position: number
  status: "active" | "completed" | "stopped" | "failed" | "interrupted"
  prompt: string
  answer: string | null
  model: string
  runtime: ChatRuntime | "mlx" | "remote_study" | ExternalProvider
  context: ChatContext
  cited_run_ids: string[]
  operation_ids: string[]
  created_at: string
  finished_at: string | null
}
export type ChatConversation = ChatConversationSummary & {
  turns: ChatTurn[]
  before_turn: number | null
  snapshots: Snapshot[]
  operation_ids: string[]
}
export type ChatConversationPage = {
  conversations: ChatConversationSummary[]
  active_conversation_id: string | null
  next_offset: number | null
}
export type ChatStudyOrigin = { conversation_id: string; turn_id: string }
export type ChatStudyConfiguration = { snapshot_id: string; start: string; split: string; as_of: string; descriptive: boolean } & ({ kind: "weekday"; per_side_cost_bps: string } | { kind: "technical"; preset: "technical-catalog:1" })
export type ChatStudyScope = ChatStudyConfiguration & { origin: ChatStudyOrigin }
export type ChatRequest = { study?: ChatStudyScope; context?: ChatContext; runtime: ChatRuntime; model: string; messages: { role: "user" | "assistant"; content: string }[] }
export type SavedChatRequest = Pick<ChatRequest, "context" | "model" | "runtime"> & {
  prompt: string
  study?: ChatStudyConfiguration
}
export type StreamEvent = { type: "operation"; operation: StudyOperationView } | { type: "reset" } | { type: "delta"; text: string } | { type: "tool"; name: string } | { type: "done"; result: ChatReply } | { type: "error"; message: string } | { type: "cancelled" }
export type ChatStreamState = { operations: StudyOperationView[]; streamId: string; text: string; tools: string[]; status: "active" | "done" | "failed" | "cancelled"; result: ChatReply | null; error: string; cancelRequested: boolean }
export function createChatStreamState(streamId: string): ChatStreamState {
  return { operations: [], streamId, text: "", tools: [], status: "active", result: null, error: "", cancelRequested: false }
}
export function applyChatStreamEvents(state: ChatStreamState, streamId: string, events: StreamEvent[], operations: StudyOperationView[] = []): ChatStreamState {
  if (state.streamId !== streamId) return state
  let next = state
  const remember = (operation: StudyOperationView) => { next = { ...next, operations: [...next.operations.filter(view => view.operation.operation_id !== operation.operation.operation_id), operation].slice(-4) } }
  for (const event of events) {
    if (event.type === "operation") { remember(event.operation); continue }
    if (next.status !== "active") continue
    if (event.type === "reset") next = { ...next, text: "" }
    else if (event.type === "delta") next = { ...next, text: next.text + event.text }
    else if (event.type === "tool") next = { ...next, tools: [...next.tools, event.name] }
    else if (event.type === "done") next = next.cancelRequested ? { ...next, status: "cancelled" } : { ...next, status: "done", result: event.result }
    else if (event.type === "error") next = { ...next, status: "failed", error: event.message }
    else next = { ...next, status: "cancelled" }
  }
  for (const operation of operations) remember(operation)
  return next
}
export function completeChatTurn(history: ChatMessage[], prompt: string, state: ChatStreamState): ChatMessage[] {
  if (state.status !== "done" || !state.result) return history
  return [...history, { role: "user", content: prompt }, { role: "assistant", content: state.result.message, tools: state.result.tool_calls.map(call => call.name), runs: state.result.cited_run_ids }]
}
export type ClientConfig = {transport: "stdio"; command: string; args: string[]; tools: string[]}
export type StudyOperationKind = "weekday" | "technical" | "catch-up" | "disclosure-reaction" | "fx-stock"
export type StudyFollowupOrigin = { follow_up: { parent_run_id: string; parent_review_id: string; closure: ArtifactReference } }
export type StudyOperationOrigin = { conversation_id: string; turn_id: string; handoff_id: string } | StudyFollowupOrigin
export type StudyOperationRequest = WeekdayRequest | TechnicalRequest | CatchUpRequest | DisclosureReactionRequest | FxStockRequest
export type StudyOperationView = {
  metadata_only?: boolean
  operation: { operation_id: string; submission_id: string; attempt_id: string; kind: StudyOperationKind; request: StudyOperationRequest; origin: StudyOperationOrigin | null; configuration: { key: string; digest: string; size: number }; created_at: string }
  signal: { operation_id: string; action: "dispatch" | "cancel"; at: string } | null
  status: "PREPARED" | "CANCELLED_BEFORE_DISPATCH" | "NEEDS_RECONCILIATION" | "RETAINED" | "UNVERIFIED"
  run: HarnessRun | null
  financial_receipt: { run_id: string; attempt_id: string; snapshot_ids: string[]; report: { key: string; digest: string; size: number } } | null
  error: { code: string; message: string } | null
  report: ResearchReport | null
}
export interface DesktopBridge {
  get_research_portfolio(): Promise<DesktopEnvelope<{ holdings: ResearchHolding[] }>>
  add_research_holding(payload: ResearchHolding): Promise<DesktopEnvelope<ResearchHolding>>
  value_research_holding(payload: HoldingValuationRequest): Promise<DesktopEnvelope<HoldingValuation>>
  remove_research_holding(payload: { holding_id: string }): Promise<DesktopEnvelope<{ holding_id: string }>>
  prepare_study_operation(payload: { submission_id: string; kind: StudyOperationKind; request: StudyOperationRequest; origin: StudyOperationOrigin | null }): Promise<DesktopEnvelope<StudyOperationView>>
  prepare_study_followup?(payload: { submission_id: string; parent_run_id: string; parent_review_id: string; request: FxStockRequest }): Promise<DesktopEnvelope<StudyOperationView>>
  execute_study_operation(payload: { operation_id: string }): Promise<DesktopEnvelope<StudyOperationView>>
  get_study_operation(payload: { operation_id: string }): Promise<DesktopEnvelope<StudyOperationView>>
  list_study_operations(payload: { offset: number; limit: number }): Promise<DesktopEnvelope<{ operations: StudyOperationView[]; next_offset: number | null }>>
  cancel_study_operation(payload: { operation_id: string }): Promise<DesktopEnvelope<StudyOperationView>>
  get_research_context_catalog?(payload?: { offset: number }): Promise<DesktopEnvelope<ResearchContextCatalog>>
  register_research_context?(payload: { kind: ResearchContextKind; reference: ArtifactReference }): Promise<DesktopEnvelope<ResearchContextRecord>>
  import_observed_context?(payload: ObservedSourceImport): Promise<DesktopEnvelope<RetainedSourceManifest>>
  select_observed_context?(payload: ObservedContextRequest): Promise<DesktopEnvelope<RetainedContextSelection>>
  get_disclosure_catalog?(): Promise<DesktopEnvelope<DisclosureCatalog>>
  verify_disclosure_input?(payload: { ref: ArtifactReference }): Promise<DesktopEnvelope<RetainedDisclosure>>
  import_disclosure_input?(payload: { disclosure_id: number; content_base64: string }): Promise<DesktopEnvelope<RetainedDisclosure>>
  retain_issuer_manifest?(payload: { manifest: JsonObject }): Promise<DesktopEnvelope<{ ref: ArtifactReference }>>
  get_client_config(): Promise<DesktopEnvelope<ClientConfig>>
  get_provider_settings?(): Promise<DesktopEnvelope<ProviderSettings[]>>
  save_provider_settings?(payload: { provider: ExternalProvider; model: string; api_key: string | null }): Promise<DesktopEnvelope<ProviderSettings[]>>
  remove_provider_credential?(payload: { provider: ExternalProvider }): Promise<DesktopEnvelope<ProviderSettings[]>>
  start_provider_stream?(payload: { conversation_id: string; prompt: string; provider: ExternalProvider; model: string; context: ChatContext }): Promise<DesktopEnvelope<{ stream_id: string; turn_id: string } | null>>
  get_remote_study_options?(payload: Record<string, never>): Promise<DesktopEnvelope<RemoteStudyOptions>>
  run_remote_chat?(payload: { conversation_id: string; turn_id: string; question: string }): Promise<DesktopEnvelope<{ turn_id: string }>>
  run_remote_study?(payload: { conversation_id: string; turn_id: string; question: string; scope_id: string }): Promise<DesktopEnvelope<{ turn_id: string; receipt_id: string; verified: boolean; reason: string }>>
  get_chat_status(payload: {runtime: ChatRuntime}): Promise<DesktopEnvelope<ChatStatus>>
  get_chat_model_preference(): Promise<DesktopEnvelope<ChatModelPreference | null>>
  set_chat_model_preference(payload: ChatModelPreference): Promise<DesktopEnvelope<ChatModelPreference>>
  list_chat_conversations(payload: { offset: number; limit: number }): Promise<DesktopEnvelope<ChatConversationPage>>
  create_chat_conversation(payload: Record<string, never>): Promise<DesktopEnvelope<ChatConversation>>
  get_chat_conversation(payload: { conversation_id: string; before_turn?: number }): Promise<DesktopEnvelope<ChatConversation>>
  rename_chat_conversation(payload: { conversation_id: string; title: string }): Promise<DesktopEnvelope<ChatConversationSummary>>
  set_chat_conversation_context(payload: { conversation_id: string; context: ChatContext }): Promise<DesktopEnvelope<ChatConversationSummary>>
  chat(payload: ChatRequest): Promise<DesktopEnvelope<ChatReply>>
  start_chat_stream(payload: { conversation_id: string; request: SavedChatRequest }): Promise<DesktopEnvelope<{ stream_id: string; turn_id: string }>>
  read_chat_stream(payload: { stream_id: string }): Promise<DesktopEnvelope<{ events: StreamEvent[]; active: boolean; operations?: StudyOperationView[] }>>
  cancel_chat_stream(payload: { stream_id: string }): Promise<DesktopEnvelope<{ stream_id: string }>>
  get_workspace(): Promise<DesktopEnvelope<Workspace>>
  get_asset_catalog(): Promise<DesktopEnvelope<AssetCatalog>>
  get_fx_catalog?(payload: { refresh: boolean }): Promise<DesktopEnvelope<FxCatalog>>
  get_fx_rates?(payload: { currency: string; start: string; end: string; attempt_id: string; refresh: boolean }): Promise<DesktopEnvelope<{ history: FxHistory | null; warning: string | null; reused: boolean }>>
  analyze_fx_reference?(payload: { snapshot_id: string; attempt_id: string; start: string; end: string }): Promise<DesktopEnvelope<FxReport>>
  replay_fx_reference?(payload: { run_id: string }): Promise<DesktopEnvelope<FxReport>>
  get_fx_reports?(): Promise<DesktopEnvelope<FxReportSummary[]>>
  discover_market_instruments?(payload: { query: string; authorized: boolean }): Promise<DesktopEnvelope<{ changed: number; has_more: boolean }>>
  sync_market_registry?(payload: { source: string; source_date: string; csv: string; authorized: boolean }): Promise<DesktopEnvelope<{ changed: number }>>
  retrieve_market_prices?(payload: CapturePayload & { authorized: boolean }): Promise<DesktopEnvelope<{ snapshot: Snapshot; reused: boolean }>>
  retrieve_licensed_market_prices?(payload: CapturePayload & { basis: string; authorized: boolean }): Promise<DesktopEnvelope<{ snapshot: Snapshot; reused: boolean }>>
  get_market_data_access?(): Promise<DesktopEnvelope<MarketDataAccess>>
  set_market_data_key?(payload: { api_key: string | null }): Promise<DesktopEnvelope<MarketDataAccess>>
  import_market_prices?(payload: MarketImport): Promise<DesktopEnvelope<{ snapshot: Snapshot }>>
  get_market_screener(payload: ScreenerRequest): Promise<DesktopEnvelope<ScreenerResult>>
  set_asset_watched(payload: AssetWatch): Promise<DesktopEnvelope<AssetWatch>>
  save_market_filter(payload: MarketFilter): Promise<DesktopEnvelope<MarketFilter>>
  remove_market_filter(payload: { name: string }): Promise<DesktopEnvelope<{ name: string }>>
  get_asset_sources(payload: { symbol: string }): Promise<DesktopEnvelope<AssetSources>>
  get_asset_history(payload: AssetHistoryRequest): Promise<DesktopEnvelope<AssetHistory>>
  start_weekday(payload: { attempt_id: string; request: WeekdayRequest }): Promise<DesktopEnvelope<ResearchReport>>
  start_technical(payload: { attempt_id: string; request: TechnicalRequest }): Promise<DesktopEnvelope<ResearchReport>>
  inspect_run(run_id: string): Promise<DesktopEnvelope<ResearchReport>>
  get_study_evidence?(payload: { run_id: string }): Promise<DesktopEnvelope<StoredStudyEvidence | null>>
  commit_study_evidence?(payload: { run_id: string }): Promise<DesktopEnvelope<StoredStudyEvidence>>
  get_study_interpretation?(payload: { run_id: string }): Promise<DesktopEnvelope<StoredStudyInterpretation | null>>
  start_study_interpretation?(payload: { run_id: string; attempt_id: string }): Promise<DesktopEnvelope<StoredStudyInterpretation>>
  get_study_reviews?(payload: { run_id: string }): Promise<DesktopEnvelope<StudyReviewHistory>>
  record_study_review?(payload: StudyReviewRequest): Promise<DesktopEnvelope<StoredStudyReview>>
  close_study_run?(payload: { run_id: string; review_id: string }): Promise<DesktopEnvelope<ResearchReport>>
  get_measurement_catalog(payload: { run_id: string }): Promise<DesktopEnvelope<MeasurementCatalog>>
  get_measurement_summaries(payload: { run_id: string; report_digest: string; filters: MeasurementFilters; offset: number; limit: number }): Promise<DesktopEnvelope<MeasurementPage>>
  review_scenario(payload: { attempt_id: string; source_run_id: string; kind: ScenarioKind; as_of: string; descriptive: boolean }): Promise<DesktopEnvelope<ResearchReport>>
  capture_prices(payload: CapturePayload): Promise<DesktopEnvelope<{ snapshot: Snapshot }>>
  quarantine_prices(payload: { attempt_id: string; snapshot_id: string }): Promise<DesktopEnvelope<{ snapshot: Snapshot }>>
}

export async function unwrapDesktop<T>(operation: Promise<DesktopEnvelope<T>>): Promise<T> {
  const response = await operation
  if (!response.ok) throw new Error(response.error.message)
  return response.data
}
export function desktopError(error: unknown): string {
  return error instanceof Error ? error.message : "The local operation could not finish. Retry the unchanged request."
}
