import Markdown from "react-markdown"
import remarkGfm from "remark-gfm"
import { markdownComponents } from "@/lib/markdown"
import { boundedReceipts, citedRunIds, contextSummary, hasTurnContext, shortId, type ToolReceipt } from "@/lib/chat-evidence"
import { providerLabels, type ChatContext, type ChatTurn, type ExternalProvider, type RemoteStudyResult } from "@/lib/desktop"

const attemptStatus: Record<ChatTurn["status"], string> = {
  active: "Responding",
  completed: "Unverified",
  failed: "Failed",
  stopped: "Stopped",
  interrupted: "Interrupted",
}

function StudyResult({ result }: { result: RemoteStudyResult }) {
  const turkish = result.language === "tr"
  const metrics = [...new Set(result.periods.flatMap(period => period.rows.map(row => row.label)))]
  return <section className="study-result-card" lang={result.language} aria-label={result.title}>
    <h3>{result.title}</h3>
    <p>{result.summary}</p>
    <table className="chat-period-comparison">
      <thead><tr><th scope="col">{turkish ? "Ölçüm" : "Measurement"}</th>
        {result.periods.map(period => <th key={period.label} scope="col">{period.label}</th>)}
      </tr></thead>
      <tbody>{metrics.map(label => <tr key={label}>
        <th scope="row">{label}</th>
        {result.periods.map(period => <td key={period.label}>{period.rows.find(row => row.label === label)?.value ?? "—"}</td>)}
      </tr>)}</tbody>
    </table>
    {!!result.limits.length && <ul>{result.limits.map(limit => <li key={limit}>{limit}</li>)}</ul>}
    <details className="chat-receipts"><summary>{turkish ? "Doğrulama kaydı" : "Verification record"}</summary><code>{result.receipt_id}</code></details>
  </section>
}

export function ChatTurnMessages({ prompt, answer, status, context, runIds, tools, receipts, research = false, remoteChat = false, provider, studyResult, onOpenRun }: {
  prompt: string
  answer?: string | null
  status: ChatTurn["status"]
  context: ChatContext
  runIds?: string[]
  tools?: string[]
  receipts?: ToolReceipt[]
  research?: boolean
  remoteChat?: boolean
  provider?: ExternalProvider
  studyResult?: RemoteStudyResult
  onOpenRun: (runId: string) => void
}) {
  const interrupted = status === "failed" || status === "stopped" || status === "interrupted"
  const citations = citedRunIds(runIds)
  const label = status === "completed" && provider ? `${providerLabels[provider]}-assisted evidence` : status === "completed" && research ? "Research result" : remoteChat && status === "completed" ? "Chat" : attemptStatus[status]
  return <>
    <article className="chat-message is-user"><strong>You</strong><div className="chat-message-content">{prompt}</div></article>
    <article className={`chat-message is-assistant${interrupted ? " is-interrupted" : ""}`}>
      <strong>HARNS · {label}</strong>
      {studyResult ? <StudyResult result={studyResult} /> : answer && <div className="chat-message-content"><Markdown components={markdownComponents} skipHtml disallowedElements={["img"]} remarkPlugins={[remarkGfm]}>{answer}</Markdown></div>}
      {!!tools?.length && <p className="chat-status">Tools used · {tools.join(", ")}</p>}
      {hasTurnContext(context) && <small className="chat-status" title={[...context.snapshot_ids, ...context.run_ids].join(", ")}>Turn context · {contextSummary(context)}</small>}
      {interrupted && <p className="chat-status">{answer ? "Partial response excluded from model history." : "No completed reply was saved."}</p>}
      {!!citations.length && <div className="chat-citations">{citations.map(runId => <button key={runId} type="button" className="text-button" title={`Run ${runId}`} aria-label={`Open report for run ${runId}`} onClick={() => onOpenRun(runId)}>Open report · {shortId(runId)}</button>)}</div>}
      {!!receipts?.length && <details className="chat-receipts"><summary>{receipts.length} tool {receipts.length === 1 ? "receipt" : "receipts"}</summary><ol>{boundedReceipts(receipts).map((receipt, index) => <li key={index}><strong>{receipt.name}</strong><dl><dt>Arguments</dt><dd><code>{receipt.arguments}</code></dd><dt>Result</dt><dd><code>{receipt.result}</code></dd></dl></li>)}</ol></details>}
    </article>
  </>
}
