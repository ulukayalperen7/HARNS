import { useEffect, useRef, useState } from "react"
import { BriefcaseBusiness, ChartNoAxesCombined, Database, FlaskConical, History, Menu, PanelLeftClose, PanelLeftOpen, MessageSquare, Settings, X } from "lucide-react"
import { PortfolioWorkspace } from "@/components/portfolio-workspace"
import { BrandMark } from "@/components/brand-mark"
import { LocalResearchPanel } from "@/components/local-research"
import { ChatPanel } from "@/components/chat-panel"
import { MarketsWorkspace } from "@/components/markets-workspace"
import { retainStudyResult } from "@/lib/workspace-state"
import { snapshotEvidence } from "@/lib/research-handoff"
import type { AssetRange, Snapshot, WorkspacePage } from "@/lib/desktop"
import type { AssetAction, SelectedEvidence, StudyHandoff, StudyResult } from "@/lib/research-workspace"

type Page = "portfolio" | "markets" | "chat" | WorkspacePage
const navigation = [
  { id: "markets", label: "Markets", icon: ChartNoAxesCombined },
  { id: "portfolio", label: "Portfolio", icon: BriefcaseBusiness },
  { id: "chat", label: "Chat", icon: MessageSquare },
  { id: "sources", label: "Sources", icon: Database },
  { id: "study", label: "New study", icon: FlaskConical },
  { id: "history", label: "History", icon: History },
  { id: "workspace", label: "Settings", icon: Settings },
] as const

function App() {
  const [page, setPage] = useState<Page>("markets")
  const [researchPage, setResearchPage] = useState<WorkspacePage>("sources")
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [sessionsOpen, setSessionsOpen] = useState(true)
  const [sessionsHost, setSessionsHost] = useState<HTMLDivElement | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [discussRequest, setDiscussRequest] = useState<{ evidence: SelectedEvidence; question?: string } | null>(null)
  const [studyHandoff, setStudyHandoff] = useState<StudyHandoff | null>(null)
  const [studyResults, setStudyResults] = useState<StudyResult[]>([])
  const [requestedRunId, setRequestedRunId] = useState<string | null>(null)
  const [assetAction, setAssetAction] = useState<AssetAction | null>(null)
  const content = useRef<HTMLElement>(null)
  const menuToggle = useRef<HTMLButtonElement>(null)
  const active = navigation.find(item => item.id === page)!
  useEffect(() => { content.current?.scrollTo({ top: 0 }) }, [page])
  useEffect(() => {
    const closeMenu = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && !event.altKey) {
        if (event.key === ".") {
          event.preventDefault()
          if (window.matchMedia("(max-width: 760px)").matches) setMenuOpen(open => !open)
          else setSidebarOpen(open => !open)
          return
        }
        const target: Page | undefined = ({"0": "markets", "1": "chat", "2": "sources", "3": "study", "4": "history", ",": "workspace"} as Record<string, Page>)[event.key]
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
  function navigate(destination: Page, action: AssetAction | null = null) {
    setAssetAction(action)
    setPage(destination)
    if (destination !== "history") setRequestedRunId(null)
    if (destination !== "chat" && destination !== "markets" && destination !== "portfolio") setResearchPage(destination)
    setMenuOpen(false)
    requestAnimationFrame(() => content.current?.focus({ preventScroll: true }))
  }
  function discuss(evidence: SelectedEvidence, question?: string) {
    setDiscussRequest({ evidence, question })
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
  function captureAsset(symbol: string) {
    navigate("sources", { id: crypto.randomUUID(), kind: "capture", symbol })
  }
  function studyAsset(snapshot: Snapshot, range: AssetRange) {
    setStudyHandoff(null)
    navigate("study", { id: crypto.randomUUID(), kind: "study", snapshot, range })
  }
  function recordStudy(result: StudyResult) {
    setStudyResults(current => retainStudyResult(current, result))
    setStudyHandoff(current => current?.id === result.handoff_id ? null : current)
  }
  return <div className="research-app" data-sidebar={sidebarOpen ? "open" : "closed"} data-sessions={sessionsOpen ? "open" : "closed"}>
    <a href="#research-content" className="skip-link">Skip to content</a>
    <aside className={`research-sidebar ${menuOpen ? "is-open" : ""}`}>
      <div className="research-brand"><BrandMark /><strong>HARNS</strong>
        <button type="button" className="sidebar-toggle" aria-label="Close main menu" title="Close main menu" aria-expanded aria-controls="research-navigation" onClick={() => setSidebarOpen(false)}><PanelLeftClose size={17} aria-hidden="true" /></button>
      </div>
      <nav id="research-navigation" aria-label="Main navigation">
        {navigation.map(({ id, label, icon: Icon }) => <button key={id} type="button" onClick={() => navigate(id)} aria-current={page === id ? "page" : undefined} className="research-nav-item">
          <Icon size={16} aria-hidden="true" /><span>{label}</span>
        </button>)}
      </nav>
      <div ref={setSessionsHost} className="sessions-slot" />
      {!sessionsOpen && sidebarOpen && <button className="sessions-reopen" aria-expanded={false} onClick={() => setSessionsOpen(true)}>Show sessions</button>}
    </aside>
    <div className="research-workspace">
      <header className="research-toolbar">
        <button ref={menuToggle} type="button" className="research-menu-toggle" onClick={() => setMenuOpen(value => !value)} aria-expanded={menuOpen} aria-controls="research-navigation" aria-label={menuOpen ? "Close navigation" : "Open navigation"}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button>
        {!sidebarOpen && <button type="button" className="sidebar-toggle" aria-label="Open main menu" title="Open main menu" aria-expanded={false} aria-controls="research-navigation" onClick={() => setSidebarOpen(true)}><PanelLeftOpen size={17} aria-hidden="true" /></button>}
        {!sidebarOpen && !sessionsOpen && <button className="history-toggle" onClick={() => setSessionsOpen(true)}>Show sessions</button>}
        <div className="research-breadcrumb"><strong>{active.label}</strong></div>

      </header>
      <main id="research-content" ref={content} tabIndex={-1} className="research-content">
        <div hidden={page !== "markets"}>
          <MarketsWorkspace active={page === "markets"} onCapture={captureAsset} onStudy={studyAsset} onDiscuss={(snapshot, question) => discuss(snapshotEvidence(snapshot), question)} onOpenRun={openRun} />
        </div>
        <div className="chat-view" hidden={page !== "chat"}>
          <ChatPanel sessionsHost={sessionsHost} sessionsOpen={sessionsOpen} onCloseSessions={() => setSessionsOpen(false)} onEnterChat={() => navigate("chat")} active={page === "chat"} discussRequest={discussRequest} onOpenModelSettings={() => navigate("workspace")} onOpenRun={openRun} onDiscussResult={result => discuss({ kind: "run", id: result.report.view.run.run_id, label: `${result.kind === "technical" ? "Technical" : "Weekday"} · ${result.report.view.run.run_id.slice(0, 8)}` })} onStartStudy={startStudy} studyResults={studyResults} />
        </div>
        <div hidden={page !== "portfolio"}><PortfolioWorkspace active={page === "portfolio"} /></div>
        <div hidden={page === "chat" || page === "markets" || page === "portfolio"}><LocalResearchPanel page={researchPage} onNavigate={navigate} onDiscuss={discuss} studyHandoff={studyHandoff} onStudyResult={recordStudy} requestedRunId={requestedRunId} assetAction={assetAction} /></div>
      </main>
    </div>
  </div>
}
export default App
