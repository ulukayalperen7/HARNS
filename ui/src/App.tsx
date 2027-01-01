import { useEffect, useRef, useState } from "react"
import { BriefcaseBusiness, ChartNoAxesCombined, FileText, FlaskConical, LayoutDashboard, Menu, Settings, X } from "lucide-react"
import { PortfolioWorkspace } from "@/components/portfolio-workspace"
import { BrandMark } from "@/components/brand-mark"
import { LocalResearchPanel } from "@/components/local-research"
import { ChatPanel } from "@/components/chat-panel"
import { MarketsWorkspace } from "@/components/markets-workspace"
import { FxMarketsView, FxResearch } from "@/components/fx-reference"
import { retainStudyResult } from "@/lib/workspace-state"
import { snapshotEvidence } from "@/lib/research-handoff"
import type { AssetRange, FxHistory, Snapshot, WorkspacePage } from "@/lib/desktop"
import type { AssetAction, SelectedEvidence, StudyHandoff, StudyResult } from "@/lib/research-workspace"

import { PageGuide } from "@/components/page-guide"
import type { Page } from "@/lib/page-guide"
const navigation = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "markets", label: "Markets", icon: ChartNoAxesCombined },
  { id: "portfolio", label: "Portfolio", icon: BriefcaseBusiness },
  { id: "study", label: "Research", icon: FlaskConical },
  { id: "history", label: "Reports", icon: FileText },
  { id: "workspace", label: "Settings", icon: Settings },
] as const

const researchNavigation = [
  { id: "study", label: "Run analysis" },
  { id: "sources", label: "Sources" },
  { id: "chat", label: "Assistant" },
] as const

function App() {
  const [page, setPage] = useState<Page>("overview")
  const [researchPage, setResearchPage] = useState<WorkspacePage>("overview")
  const [sessionsHost, setSessionsHost] = useState<HTMLDivElement | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [discussRequest, setDiscussRequest] = useState<{ evidence: SelectedEvidence; question?: string } | null>(null)
  const [studyHandoff, setStudyHandoff] = useState<StudyHandoff | null>(null)
  const [studyResults, setStudyResults] = useState<StudyResult[]>([])
  const [requestedRunId, setRequestedRunId] = useState<string | null>(null)
  const [assetAction, setAssetAction] = useState<AssetAction | null>(null)
  const [market, setMarket] = useState<"equities" | "fx">("equities")
  const [fxStudy, setFxStudy] = useState<FxHistory | null>(null)
  const content = useRef<HTMLElement>(null)
  const menuToggle = useRef<HTMLButtonElement>(null)
  const researchActive = researchNavigation.some(item => item.id === page)
  const active = navigation.find(item => item.id === (researchActive ? "study" : page))!
  useEffect(() => { content.current?.scrollTo({ top: 0 }) }, [page])
  useEffect(() => {
    const closeMenu = (event: KeyboardEvent) => {
      if (document.querySelector("dialog[open]")) return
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
    setFxStudy(null)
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
  function studyAsset(snapshot: Snapshot, range: AssetRange) {
    setStudyHandoff(null)
    navigate("study", { id: crypto.randomUUID(), kind: "study", snapshot, range })
  }
  function recordStudy(result: StudyResult) {
    setStudyResults(current => retainStudyResult(current, result))
    setStudyHandoff(current => current?.id === result.handoff_id ? null : current)
  }
  return <div className="research-app product-workspace">
    <a href="#research-content" className="skip-link">Skip to content</a>
    <aside id="workspace-sidebar" className={`research-sidebar ${menuOpen ? "is-open" : ""}`}>
      <div className="research-brand"><span className="product-mark"><BrandMark /></span><strong>HARNS</strong></div>
      <nav id="research-navigation" aria-label="Main navigation">
        {navigation.map(({ id, label, icon: Icon }) => <button key={id} type="button" onClick={() => navigate(id)} aria-current={active.id === id ? "page" : undefined} className="research-nav-item">
          <Icon size={16} aria-hidden="true" /><span>{label}</span>
        </button>)}
      </nav>
    </aside>
    <div className="research-workspace">
      <header className="research-toolbar">
        <button ref={menuToggle} type="button" className="research-menu-toggle" onClick={() => setMenuOpen(value => !value)} aria-expanded={menuOpen} aria-controls="workspace-sidebar" aria-label={menuOpen ? "Close navigation" : "Open navigation"}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button>
        <div className="research-breadcrumb"><strong>{active.label}</strong></div>
        <PageGuide key={page} page={page} label={researchNavigation.find(item => item.id === page)?.label ?? active.label} />
      </header>
      {researchActive && <nav className="product-subnav" aria-label="Research navigation">
        {researchNavigation.map(item => <button key={item.id} type="button" aria-current={page === item.id ? "page" : undefined} onClick={() => navigate(item.id)}>{item.label}</button>)}
      </nav>}
      <main id="research-content" ref={content} tabIndex={-1} className="research-content">
        <div hidden={page !== "markets"}>
          <nav className="product-subnav" aria-label="Market coverage">
            <button type="button" aria-current={market === "equities" ? "page" : undefined} onClick={() => setMarket("equities")}>BIST equities</button>
            <button type="button" aria-current={market === "fx" ? "page" : undefined} onClick={() => setMarket("fx")}>Foreign exchange</button>
          </nav>
          <div hidden={market !== "equities"}>
            <MarketsWorkspace active={page === "markets" && market === "equities"} onStudy={studyAsset} onDiscuss={(snapshot, question) => discuss(snapshotEvidence(snapshot), question)} onOpenRun={openRun} />
          </div>
          <div hidden={market !== "fx"}>
            <FxMarketsView active={page === "markets" && market === "fx"} onResearch={history => { navigate("study"); setFxStudy(history) }} />
          </div>
        </div>
        <div className="chat-view assistant-layout" hidden={page !== "chat"}>
          <aside className="assistant-sessions" aria-label="Saved conversations">
            <h2>Conversations</h2>
            <div ref={setSessionsHost} className="sessions-slot" />
          </aside>
          <ChatPanel sessionsHost={sessionsHost} onEnterChat={() => navigate("chat")} active={page === "chat"} discussRequest={discussRequest} onOpenRun={openRun} onDiscussResult={result => discuss({ kind: "run", id: result.report.view.run.run_id, label: `${result.kind === "technical" ? "Technical" : "Weekday"} · ${result.report.view.run.run_id.slice(0, 8)}` })} onStartStudy={startStudy} studyResults={studyResults} />
        </div>
        <div hidden={page !== "portfolio"}><PortfolioWorkspace active={page === "portfolio"} /></div>
        {page === "study" && fxStudy && <FxResearch key={fxStudy.snapshot_id} history={fxStudy} onReports={() => navigate("history")} />}
        <div hidden={page === "chat" || page === "markets" || page === "portfolio" || (page === "study" && fxStudy !== null)}><LocalResearchPanel page={researchPage} onNavigate={navigate} onDiscuss={discuss} studyHandoff={studyHandoff} onStudyResult={recordStudy} requestedRunId={requestedRunId} assetAction={assetAction} /></div>
      </main>
    </div>
  </div>
}
export default App
