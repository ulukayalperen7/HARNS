import type { ChatStreamState, JsonValue, Snapshot } from "./desktop"
import type { SelectedEvidence, StudyHandoff, StudyKind, StudyResult, SubmittedChatContext } from "./research-workspace"

/** One tool call from the canonical done payload of a completed reply. */
export type ToolReceipt = { name: string; arguments: ToolReceiptRecord; result: JsonValue }
type ToolReceiptRecord = { [key: string]: JsonValue }

/** Completed conversation record with locally owned research metadata; core desktop.ChatMessage stays untouched. */
export type ResearchChatMessage = {
  role: "user" | "assistant"
  content: string
  tools?: string[]
  runs?: string[]
  conversationId?: string
  turnId?: string
  context?: SubmittedChatContext
  receipts?: ToolReceipt[]
}

export type SnapshotEvidence = SelectedEvidence & { kind: "snapshot" }

export type StudyResultCard = {
  runId: string
  state: string
  stateLabel: string
  headline: string
  badgeClass: string
  assessmentLabel: string
  parametersText: string
  snapshotId: string
  kindLabel: string
  handoffId: string
  turnId: string
  conversationId: string
}

export function shortId(value: string) { return value.slice(0, 8) }

function humanize(value: string) { return value.replaceAll("_", " ").toLowerCase() }

function textOf(value: JsonValue | undefined): string | null { return typeof value === "string" ? value : null }

/** Freeze an independent {snapshot_ids, run_ids} context from the current selection. */
export function freezeContext(evidence: SelectedEvidence[]): SubmittedChatContext {
  const snapshotIds: string[] = []
  const runIds: string[] = []
  for (const item of evidence) {
    if (item.kind === "snapshot") { if (!snapshotIds.includes(item.id)) snapshotIds.push(item.id) }
    else if (!runIds.includes(item.id)) runIds.push(item.id)
  }
  return { snapshot_ids: snapshotIds, run_ids: runIds }
}

/** The request carries explicit context only when evidence is actually selected. */
export function requestContext(context: SubmittedChatContext): SubmittedChatContext | undefined {
  return context.snapshot_ids.length || context.run_ids.length ? context : undefined
}

export function hasTurnContext(context: SubmittedChatContext | undefined): boolean {
  return Boolean(context && (context.snapshot_ids.length || context.run_ids.length))
}

export function contextSummary(context: SubmittedChatContext): string {
  const parts: string[] = []
  if (context.snapshot_ids.length) parts.push(`snapshots ${context.snapshot_ids.map(shortId).join(", ")}`)
  if (context.run_ids.length) parts.push(`runs ${context.run_ids.map(shortId).join(", ")}`)
  return parts.join(" · ")
}

/** Commit the paired prompt and authoritative reply with the turn's frozen context and identity. */
export function completeResearchTurn(history: ResearchChatMessage[], prompt: string, state: ChatStreamState, identity: { conversationId: string; turnId: string; context: SubmittedChatContext }): ResearchChatMessage[] {
  if (state.status !== "done" || !state.result) return history
  const result = state.result
  return [
    ...history,
    { role: "user", content: prompt, conversationId: identity.conversationId, turnId: identity.turnId },
    {
      role: "assistant",
      content: result.message,
      tools: result.tool_calls.map(call => call.name),
      runs: result.cited_run_ids,
      conversationId: identity.conversationId,
      turnId: identity.turnId,
      context: identity.context,
      receipts: result.tool_calls,
    },
  ]
}

/** The most recent real user turn identity in this conversation. */
export function latestTurnId(messages: ResearchChatMessage[]): string | null {
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    const message = messages[index]
    if (message?.role === "user" && message.turnId) return message.turnId
  }
  return null
}

/** Build an exact study handoff: fresh identity, real turn, deep-cloned snapshot. */
export function createStudyHandoff(conversationId: string, turnId: string, kind: StudyKind, snapshot: Snapshot): StudyHandoff {
  return { id: crypto.randomUUID(), conversation_id: conversationId, turn_id: turnId, kind, snapshot: structuredClone(snapshot) }
}

/** Only an accepted snapshot can originate a study; rejected snapshots stay discussable diagnostics. */
export function canOriginateStudy(evidence: SelectedEvidence): boolean {
  return evidence.kind === "snapshot" && !evidence.snapshot.rejected
}

/** Result cards render only for the conversation that originated them. */
export function visibleStudyResults(results: StudyResult[], conversationId: string): StudyResult[] {
  return results.filter(result => result.conversation_id === conversationId)
}

/** Trusted local actions come only from the done payload's cited run IDs. */
export function citedRunIds(runs: string[] | undefined): string[] {
  const ids: string[] = []
  for (const id of runs ?? []) if (typeof id === "string" && id && !ids.includes(id)) ids.push(id)
  return ids
}

function boundedText(value: string, limit: number): string {
  return value.length > limit ? `${value.slice(0, limit)}…` : value
}

/** Bounded plain-text rendering of canonical tool receipts; never raw HTML or app actions. */
export function boundedReceipts(receipts: ToolReceipt[], maxCount = 8, maxText = 400): { name: string; arguments: string; result: string }[] {
  return receipts.slice(0, maxCount).map(receipt => ({
    name: receipt.name,
    arguments: boundedText(JSON.stringify(receipt.arguments) ?? "null", maxText),
    result: boundedText(JSON.stringify(receipt.result) ?? "null", maxText),
  }))
}

function headlineFor(state: string): string {
  if (state === "COMPLETED") return "Saved calculation"
  if (state === "BLOCKED") return "Blocked calculation"
  if (state === "FAILED") return "Failed calculation"
  if (state === "CANCELLED") return "Cancelled calculation"
  if (state === "HUMAN_REVIEW_PENDING") return "Awaiting human review"
  return humanize(state)
}

function badgeFor(state: string): string {
  if (state === "COMPLETED") return "is-connected"
  if (state === "BLOCKED" || state === "FAILED") return "is-error"
  if (state === "CANCELLED" || state === "HUMAN_REVIEW_PENDING") return "is-warning"
  return ""
}

/** Truthful display identity for a saved study result, straight from its retained report. */
export function describeStudyResult(result: StudyResult): StudyResultCard {
  const view = result.report.view
  const runId = textOf(view.run.run_id) ?? ""
  const state = textOf(view.run.state) ?? "UNKNOWN"
  const assessment = textOf(view.run.assessment) ?? textOf(view.result?.assessment)
  return {
    runId,
    state,
    stateLabel: humanize(state),
    headline: assessment === "BLOCKED_BY_DATA_QUALITY" ? "Blocked calculation" : headlineFor(state),
    badgeClass: assessment === "BLOCKED_BY_DATA_QUALITY" ? "is-error" : badgeFor(state),
    assessmentLabel: assessment ? humanize(assessment) : "Not assessed",
    parametersText: boundedText(JSON.stringify(result.parameters ?? {}) ?? "{}", 300),
    snapshotId: result.snapshot_id,
    kindLabel: result.kind === "technical" ? "Technical study" : "Weekday study",
    handoffId: result.handoff_id,
    turnId: result.turn_id,
    conversationId: result.conversation_id,
  }
}
