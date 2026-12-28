import { Activity, CalendarDays, ChartNoAxesCombined, Coins, FileText } from "lucide-react"
import type { StudyFormMode } from "@/lib/research-handoff"

const questions = [
  { mode: "new", name: "Weekday patterns", description: "Do early-week moves repeat later in the week?", icon: CalendarDays },
  { mode: "technical", name: "Technical events", description: "What followed a price or volume signal?", icon: Activity },
  { mode: "catch-up", name: "Sector catch-up", description: "Did lagging stocks close the gap to peers?", icon: ChartNoAxesCombined },
  { mode: "disclosure-reaction", name: "Disclosure reactions", description: "How did prices change after a filing?", icon: FileText },
  { mode: "fx-stock", name: "FX and stock", description: "How did stock and exchange-rate returns move together?", icon: Coins },
] as const

export function ResearchQuestion({ value, onChange }: { value: StudyFormMode; onChange: (mode: StudyFormMode) => void }) {
  return <fieldset className="research-question">
    <legend>What do you want to analyze?</legend>
    <div className="question-grid">
      {questions.map(({ mode, name, description, icon: Icon }) => <label className="question-option" key={mode}>
        <input type="radio" name="research-question" value={mode} checked={value === mode} onChange={() => onChange(mode)} />
        <Icon size={18} aria-hidden="true" />
        <span><strong>{name}</strong><small>{description}</small></span>
      </label>)}
    </div>
    <button type="button" className="text-button" aria-pressed={value === "review"} onClick={() => onChange("review")}>Verify a saved calculation</button>
  </fieldset>
}
