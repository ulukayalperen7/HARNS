import type { JsonObject, ResearchReport, Snapshot, TechnicalParameters } from "./desktop"
import type { SelectedEvidence, StudyHandoff, StudyKind, StudyResult } from "./research-workspace"

export type StudyFormMode = "new" | "technical" | "catch-up" | "disclosure-reaction" | "fx-stock" | "review"

/** Map a conversation study handoff onto the existing study form mode selector. */
export function studyFormModeForHandoff(handoff: StudyHandoff): "new" | "technical" {
  return handoff.kind === "weekday" ? "new" : "technical"
}

function frozen<T extends object>(value: T): T {
  for (const child of Object.values(value)) {
    if (child && typeof child === "object") frozen(child)
  }
  return Object.freeze(value)
}

/** Immutable copy of the exact submitted weekday parameters. */
export function freezeWeekdayParameters(parameters: { start: string; split: string; as_of: string; per_side_cost_bps: string }): JsonObject {
  return frozen({ start: parameters.start, split: parameters.split, as_of: parameters.as_of, per_side_cost_bps: parameters.per_side_cost_bps })
}

/** Immutable deep copy of the exact submitted technical parameters, including shared indicator/trend defaults. */
export function freezeTechnicalParameters(parameters: TechnicalParameters): JsonObject {
  return frozen({
    start: parameters.start,
    split: parameters.split,
    as_of: parameters.as_of,
    indicators: frozen({ ...parameters.indicators }),
    trend: frozen({
      ...parameters.trend,
      sma_periods: frozen([...parameters.trend.sma_periods]),
      ema_periods: frozen([...parameters.trend.ema_periods]),
    }),
    horizons: frozen([...parameters.horizons]),
    high_volume_ratio: parameters.high_volume_ratio,
    min_sample: parameters.min_sample,
    persistence: parameters.persistence,
  })
}

/** Snapshot evidence for conversation selection; rejected snapshots stay discussable for diagnostics. */
export function snapshotEvidence(snapshot: Snapshot): SelectedEvidence {
  return { kind: "snapshot", id: snapshot.snapshot_id, label: `${snapshot.symbol} · ${snapshot.snapshot_id.slice(0, 8)}`, snapshot }
}

/** Run evidence for conversation selection, labelled with the actual scenario kind or short run ID. */
export function runEvidence(runId: string, kindLabel: string | null): SelectedEvidence {
  const shortId = runId.slice(0, 8)
  return { kind: "run", id: runId, label: kindLabel ? `${kindLabel} · ${shortId}` : shortId }
}

/** Bind a successfully returned report to its original conversation handoff and exact submitted inputs. */
export function buildStudyResult(handoff: StudyHandoff, kind: StudyKind, snapshotId: string, parameters: JsonObject, report: ResearchReport): StudyResult {
  const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T
  return frozen({
    handoff_id: handoff.id,
    conversation_id: handoff.conversation_id,
    turn_id: handoff.turn_id,
    kind,
    snapshot_id: snapshotId,
    parameters: frozen(copy(parameters)),
    report: frozen(copy(report)),
  })
}

/** Identity of a retained study result: the actual run the financial authority returned. */
export function studyResultRunId(result: StudyResult): string {
  return result.report.view.run.run_id
}

export type RetainedStudyDecision = { retained: ReadonlySet<string>; emit: StudyResult | null }

/** Emit each retained result identity once; an idempotent retry returning the same run produces no synthetic duplicate. */
export function retainStudyResult(retained: ReadonlySet<string>, result: StudyResult): RetainedStudyDecision {
  const runId = studyResultRunId(result)
  if (retained.has(runId)) return { retained, emit: null }
  return { retained: new Set(retained).add(runId), emit: result }
}

export type HandoffBindingEvent =
  | { type: "applied"; handoff: StudyHandoff }
  | { type: "manual-source" }
  | { type: "manual-mode" }

/**
 * Unsubmitted handoff binding. A manual source or mode switch cancels it (the user took over the
 * form); a new handoff replaces it. Once a submission captures the binding, later form edits or
 * navigation cannot relabel that captured action.
 */
export function nextHandoffBinding(_binding: StudyHandoff | null, event: HandoffBindingEvent): StudyHandoff | null {
  if (event.type === "applied") return event.handoff
  return null
}

function lowered(value: string) { return value.replaceAll("_", " ").toLowerCase() }

/** True only when the returned run completed its calculation; blocked or failed saved runs are not successes. */
export function completedCalculation(report: ResearchReport): boolean {
  const run = report.view.run
  const assessment = typeof run.assessment === "string" ? run.assessment : null
  return run.state === "HUMAN_REVIEW_PENDING" && assessment !== "BLOCKED_BY_DATA_QUALITY"
}

/** Truthful post-submit notice: a saved but blocked/failed run never reads as a successful calculation. */
export function studyRunNotice(studyLabel: string, report: ResearchReport): string {
  if (completedCalculation(report)) return `${studyLabel} saved.`
  const run = report.view.run
  const assessment = typeof run.assessment === "string" ? run.assessment : null
  const detail = `${lowered(run.state)}${assessment ? ` · ${lowered(assessment)}` : ""}`
  return `${studyLabel} retained without completing the calculation: ${detail}.`
}

/** Queue external citation inspections without dropping or reordering requests; repeats of the pending tail are collapsed. */
export function enqueueInspection(queue: readonly string[], runId: string): string[] {
  if (queue[queue.length - 1] === runId) return [...queue]
  return [...queue, runId]
}

export function dequeueInspection(queue: readonly string[]): { runId: string | null; queue: string[] } {
  if (!queue.length) return { runId: null, queue: [] }
  return { runId: queue[0], queue: queue.slice(1) }
}

/** Clear only the handoff that produced this result; a newer request stays selected. */
export function handoffAfterResult(current: StudyHandoff | null, submittedId: string): StudyHandoff | null {
  return current?.id === submittedId ? null : current
}

/** An unapplied conversation handoff returns to its form once the active operation is idle. */
export function shouldApplyStudyHandoff(handoffId: string | null, appliedId: string | null, busy: boolean): boolean {
  return handoffId !== null && handoffId !== appliedId && !busy
}
