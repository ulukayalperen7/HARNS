import { useEffect, useRef, useState } from "react"
import { Database, FlaskConical, History, Menu, MessageSquare, Settings, X } from "lucide-react"
import { BrandMark } from "@/components/brand-mark"
import { LocalResearchPanel } from "@/components/local-research"
import { ChatPanel } from "@/components/chat-panel"
import { addEvidence, retainStudyResult } from "@/lib/workspace-state"
import type { SelectedEvidence, StudyHandoff, StudyResult } from "@/lib/research-workspace"

type Page = "chat" | "sources" | "study" | "history" | "workspace"
const navigation = [
  { id: "chat", label: "Chat", icon: MessageSquare },
  { id: "sources", label: "Sources", icon: Database },
  { id: "study", label: "New study", icon: FlaskConical },
  { id: "history", label: "History", icon: History },
  { id: "workspace", label: "Settings", icon: Settings },
] as const

function App() {
  const [page, setPage] = useState<Page>("chat")
  const [researchPage, setResearchPage] = useState<Exclude<Page, "chat">>("sources")
  const [menuOpen, setMenuOpen] = useState(false)
  const [selectedEvidence, setSelectedEvidence] = useState<SelectedEvidence[]>([])
  const [contextError, setContextError] = useState("")
  const [studyHandoff, setStudyHandoff] = useState<StudyHandoff | null>(null)
  const [studyResults, setStudyResults] = useState<StudyResult[]>([])
  const [requestedRunId, setRequestedRunId] = useState<string | null>(null)
  const content = useRef<HTMLElement>(null)
  const menuToggle = useRef<HTMLButtonElement>(null)
  const active = navigation.find(item => item.id === page)!
  useEffect(() => {
    document.documentElement.dataset.theme = "light"
    document.querySelector('meta[name="color-scheme"]')?.setAttribute("content", "light")
  }, [])
  useEffect(() => { content.current?.scrollTo({ top: 0 }) }, [page])
  useEffect(() => {
    const closeMenu = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && !event.altKey) {
        const target: Page | undefined = ({"1": "chat", "2": "sources", "3": "study", "4": "history", ",": "workspace"} as Record<string, Page>)[event.key]
        if (target) { event.preventDefault(); navigate(target); return }
      }
      if (event.key === "Escape" && menuOpen) {
        setMenuOpen(false)
        menuToggle.current?.focus()
      }
    }
    window.addEventListener("keydown", closeMenu)
    return () => window.removeEventListener("keydown", closeMenu)
  }, [menuOpen])
  function navigate(destination: Page) {
    setPage(destination)
    if (destination !== "history") setRequestedRunId(null)
    if (destination !== "chat") setResearchPage(destination)
    setMenuOpen(false)
    requestAnimationFrame(() => content.current?.focus({ preventScroll: true }))
  }
  function discuss(evidence: SelectedEvidence) {
    const result = addEvidence(selectedEvidence, evidence)
    setSelectedEvidence(result.evidence)
    setContextError(result.error)
    navigate("chat")
  }
  function openRun(runId: string) {
    setRequestedRunId(runId)
    navigate("history")
  }
  function startStudy(handoff: StudyHandoff) {
    setStudyHandoff(structuredClone(handoff))
    navigate("study")
  }
  function recordStudy(result: StudyResult) {
    setStudyResults(current => retainStudyResult(current, result))
    setStudyHandoff(current => current?.id === result.handoff_id ? null : current)
  }
  return <div className="research-app">
    <a href="#research-content" className="skip-link">Skip to content</a>
    <aside className={`research-sidebar ${menuOpen ? "is-open" : ""}`}>
      <div className="research-brand"><BrandMark /><strong>HARNS</strong></div>
      <nav id="research-navigation" aria-label="Main navigation">
        {navigation.map(({ id, label, icon: Icon }) => <button key={id} type="button" onClick={() => navigate(id)} aria-current={page === id ? "page" : undefined} className="research-nav-item">
          <Icon size={16} aria-hidden="true" /><span>{label}</span>
        </button>)}
      </nav>
    </aside>
    <div className="research-workspace">
      <header className="research-toolbar">
        <button ref={menuToggle} type="button" className="research-menu-toggle" onClick={() => setMenuOpen(value => !value)} aria-expanded={menuOpen} aria-controls="research-navigation" aria-label={menuOpen ? "Close navigation" : "Open navigation"}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button>
        <div className="research-breadcrumb"><strong>{active.label}</strong></div>

      </header>
      <main id="research-content" ref={content} tabIndex={-1} className="research-content">
        <div className="chat-view" hidden={page !== "chat"}>
          {contextError && <p role="alert" className="notice is-error">{contextError}</p>}
          <ChatPanel selectedEvidence={selectedEvidence} onRemoveEvidence={(kind, id) => { setSelectedEvidence(current => current.filter(item => item.kind !== kind || item.id !== id)); setContextError("") }} onOpenRun={openRun} onDiscussResult={result => discuss({ kind: "run", id: result.report.view.run.run_id, label: `${result.kind === "technical" ? "Technical" : "Weekday"} · ${result.report.view.run.run_id.slice(0, 8)}` })} onStartStudy={startStudy} studyResults={studyResults} />
        </div>
        <div hidden={page === "chat"}><LocalResearchPanel page={researchPage} onNavigate={navigate} onDiscuss={discuss} studyHandoff={studyHandoff} onStudyResult={recordStudy} requestedRunId={requestedRunId} /></div>
      </main>
    </div>
  </div>
}
export default App
