import Markdown from "react-markdown"
import remarkGfm from "remark-gfm"
import { markdownComponents } from "@/lib/markdown"
import { boundedReceipts, citedRunIds, contextSummary, hasTurnContext, shortId, type ToolReceipt } from "@/lib/chat-evidence"
import type { ChatContext, ChatTurn } from "@/lib/desktop"

const attemptStatus: Record<ChatTurn["status"], string> = {
  active: "Responding",
  completed: "Unverified",
  failed: "Failed",
  stopped: "Stopped",
  interrupted: "Interrupted",
}

export function ChatTurnMessages({ prompt, answer, status, context, runIds, tools, receipts, research = false, onOpenRun }: {
  prompt: string
  answer?: string | null
  status: ChatTurn["status"]
  context: ChatContext
  runIds?: string[]
  tools?: string[]
  receipts?: ToolReceipt[]
  research?: boolean
  onOpenRun: (runId: string) => void
}) {
  const interrupted = status === "failed" || status === "stopped" || status === "interrupted"
  const citations = citedRunIds(runIds)
  return <>
    <article className="chat-message is-user"><strong>You</strong><div className="chat-message-content">{prompt}</div></article>
    <article className={`chat-message is-assistant${interrupted ? " is-interrupted" : ""}`}>
      <strong>HARNS · {research && status === "completed" ? "Research result" : attemptStatus[status]}</strong>
      {answer && <div className="chat-message-content"><Markdown components={markdownComponents} skipHtml disallowedElements={["img"]} remarkPlugins={[remarkGfm]}>{answer}</Markdown></div>}
      {!!tools?.length && <p className="chat-status">Tools used · {tools.join(", ")}</p>}
      {hasTurnContext(context) && <small className="chat-status" title={[...context.snapshot_ids, ...context.run_ids].join(", ")}>Turn context · {contextSummary(context)}</small>}
      {interrupted && <p className="chat-status">{answer ? "Partial response excluded from model history." : "No completed reply was saved."}</p>}
      {!!citations.length && <div className="chat-citations">{citations.map(runId => <button key={runId} type="button" className="text-button" title={`Run ${runId}`} aria-label={`Open report for run ${runId}`} onClick={() => onOpenRun(runId)}>Open report · {shortId(runId)}</button>)}</div>}
      {!!receipts?.length && <details className="chat-receipts"><summary>{receipts.length} tool {receipts.length === 1 ? "receipt" : "receipts"}</summary><ol>{boundedReceipts(receipts).map((receipt, index) => <li key={index}><strong>{receipt.name}</strong><dl><dt>Arguments</dt><dd><code>{receipt.arguments}</code></dd><dt>Result</dt><dd><code>{receipt.result}</code></dd></dl></li>)}</ol></details>}
    </article>
  </>
}
