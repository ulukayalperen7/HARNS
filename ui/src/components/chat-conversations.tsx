import { useState } from "react"
import { MessageSquare, PanelLeftClose, Pencil, Plus } from "lucide-react"
import type { ChatConversationSummary } from "@/lib/desktop"

type ConversationListProps = {
  current: ChatConversationSummary | null
  conversations: ChatConversationSummary[]
  disabled: boolean
  hasMore: boolean
  onOpen: (id: string) => void
  onCreate: () => void
  onClose: () => void
  onMore: () => void
}

const dateFormat = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" })

export function ChatConversations({ current, conversations, disabled, hasMore, onOpen, onCreate, onMore, onClose }: ConversationListProps) {
  return <aside id="saved-conversations" className="chat-conversations" aria-label="Saved conversations">
    <div className="chat-conversations-heading">
      <span>Sessions</span>
      <button type="button" className="history-toggle" title="Close chat history" aria-label="Close chat history" aria-expanded aria-controls="saved-conversations" onClick={onClose}><PanelLeftClose size={16} aria-hidden="true" /></button>
    </div>
      <button type="button" className="chat-new-conversation" onClick={onCreate} disabled={disabled}><Plus size={14} aria-hidden="true" /> New chat</button>
    <div className="chat-conversation-list">
      {conversations.map(conversation => {
        const active = conversation.conversation_id === current?.conversation_id
        return <button type="button" className="chat-conversation-item" key={conversation.conversation_id} aria-current={active ? "true" : undefined} disabled={disabled} onClick={() => onOpen(conversation.conversation_id)}>
          <MessageSquare size={15} aria-hidden="true" />
          <span title={conversation.title}>{conversation.title}</span>
          <time dateTime={conversation.updated_at}>{dateFormat.format(new Date(conversation.updated_at))}</time>
        </button>
      })}
      {hasMore && <button type="button" className="text-button chat-more-conversations" disabled={disabled} onClick={onMore}>More conversations</button>}
    </div>
  </aside>
}

export function ChatConversationTitle({ conversation, disabled, onRename }: {
  conversation: ChatConversationSummary | null
  disabled: boolean
  onRename: (title: string) => Promise<boolean>
}) {
  const [title, setTitle] = useState<string | null>(null)
  if (title !== null) return <form className="chat-title-form" onSubmit={async event => {
    event.preventDefault()
    if (title.trim() && await onRename(title.trim())) setTitle(null)
  }}>
    <input aria-label="Conversation name" value={title} maxLength={120} disabled={disabled} autoFocus onFocus={event => event.target.select()} onChange={event => setTitle(event.target.value)} onKeyDown={event => { if (event.key === "Escape") setTitle(null) }} />
    <button type="submit" disabled={disabled || !title.trim()}>Save name</button>
    <button type="button" className="text-button" onClick={() => setTitle(null)}>Cancel</button>
  </form>
  return <div className="chat-conversation-title">
    <h1>{conversation?.title ?? "Chat"}</h1>
    {conversation && <button type="button" className="text-button chat-rename-conversation" disabled={disabled} aria-label="Rename conversation" title="Rename conversation" onClick={() => setTitle(conversation.title)}><Pencil size={15} aria-hidden="true" /></button>}
  </div>
}
