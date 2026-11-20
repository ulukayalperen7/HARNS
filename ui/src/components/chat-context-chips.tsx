import type { SelectedEvidence, StudyKind } from "@/lib/research-workspace"
import { canOriginateStudy } from "@/lib/chat-evidence"

/** Removable evidence chips beside the composer; accepted snapshots offer study origination. */
export function ChatContextChips({ evidence, onRemove, onStartStudy }: {
  evidence: SelectedEvidence[]
  onRemove: (kind: SelectedEvidence["kind"], id: string) => void
  onStartStudy: (kind: StudyKind, evidence: SelectedEvidence & { kind: "snapshot" }) => void
}) {
  if (!evidence.length) return null
  return <div className="chat-context-chips" aria-label="Selected conversation context">
    {evidence.map(item => {
      const rejected = item.kind === "snapshot" && item.snapshot.rejected
      return <span key={`${item.kind}:${item.id}`} className={`context-chip${rejected ? " is-rejected" : ""}`}>
        <span className="status-badge">{item.kind === "snapshot" ? "Snapshot" : "Run"}</span>
        <span className="context-chip-label" title={item.id}>{item.label}</span>
        {rejected && <span className="status-badge is-error">Rejected</span>}
        {item.kind === "snapshot" && <>
          <button type="button" className="text-button" disabled={rejected} title={rejected ? "A rejected snapshot can be discussed for diagnostics, but cannot start a study." : "Open the weekday study form with this snapshot."} onClick={() => { if (canOriginateStudy(item)) onStartStudy("weekday", item) }}>Weekday study</button>
          <button type="button" className="text-button" disabled={rejected} title={rejected ? "A rejected snapshot can be discussed for diagnostics, but cannot start a study." : "Open the technical study form with this snapshot."} onClick={() => { if (canOriginateStudy(item)) onStartStudy("technical", item) }}>Technical study</button>
        </>}
        <button type="button" className="text-button context-chip-remove" aria-label={`Remove ${item.label} from conversation context`} onClick={() => onRemove(item.kind, item.id)}>Remove</button>
      </span>
    })}
  </div>
}
