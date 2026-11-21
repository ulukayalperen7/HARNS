import { useRef } from "react"
import { CircleHelp, X } from "lucide-react"
import { pageGuides, type Page } from "@/lib/page-guide"

export function PageGuide({ page, label }: { page: Page; label: string }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const trigger = useRef<HTMLButtonElement>(null)
  const guide = pageGuides[page]
  return <>
    <button type="button" ref={trigger} className="guide-trigger" aria-label={label + " sayfa rehberi"} title="Sayfa rehberi" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}>
      <CircleHelp size={18} aria-hidden="true" />
    </button>
    <dialog ref={dialog} className="page-guide" lang="tr" aria-labelledby="guide-title" onClose={() => trigger.current?.focus()} onClick={event => {
      if (event.target === event.currentTarget) dialog.current?.close()
    }}>
      <div className="guide-head">
        <h2 id="guide-title">{label} rehberi</h2>
        <button type="button" autoFocus className="guide-close" aria-label="Rehberi kapat" onClick={() => dialog.current?.close()}><X size={18} aria-hidden="true" /></button>
      </div>
      <div className="guide-body" tabIndex={0}><p>{guide.intro}</p>
        <dl>{guide.topics.map(([term, meaning]) => <div key={term}><dt>{term}</dt><dd>{meaning}</dd></div>)}</dl>
      </div>
    </dialog>
  </>
}
