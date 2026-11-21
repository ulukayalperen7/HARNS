import type { AssetRange, ChatContext, JsonObject, ResearchReport, Snapshot, WorkspacePage } from "./desktop"

export type SelectedEvidence =
  | { kind: "snapshot"; id: string; label: string; snapshot: Snapshot | null }
  | { kind: "run"; id: string; label: string }
export type StudyKind = "weekday" | "technical"
export type StudyHandoff = {
  id: string
  conversation_id: string
  turn_id: string
  kind: StudyKind
  snapshot: Snapshot
}
export type StudyResult = {
  handoff_id: string
  conversation_id: string
  turn_id: string
  kind: StudyKind
  snapshot_id: string
  parameters: JsonObject
  report: ResearchReport
}
export type ResearchChatProps = {
  sessionsHost: HTMLDivElement | null
  sessionsOpen: boolean
  onCloseSessions: () => void
  onEnterChat: () => void
  active: boolean
  discussRequest: { evidence: SelectedEvidence; question?: string } | null
  onOpenModelSettings: () => void
  onOpenRun: (runId: string) => void
  onDiscussResult: (result: StudyResult) => void
  onStartStudy: (handoff: StudyHandoff) => void
  studyResults: StudyResult[]
}
export type AssetAction = { id: string } & (
  | { kind: "capture"; symbol: string }
  | { kind: "study"; snapshot: Snapshot; range: AssetRange }
)
export type ResearchPanelProps = {
  page: WorkspacePage
  onNavigate: (page: WorkspacePage) => void
  onDiscuss: (evidence: SelectedEvidence) => void
  studyHandoff: StudyHandoff | null
  onStudyResult: (result: StudyResult) => void
  requestedRunId: string | null
  assetAction: AssetAction | null
}
export type SubmittedChatContext = ChatContext
