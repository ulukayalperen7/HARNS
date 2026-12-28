import { useApplication } from "@/lib/application-client"
import { useEffect, useState } from "react"
import { desktopError, unwrapDesktop, type ResearchReport, type StudyFollowupOrigin } from "@/lib/desktop"
import { studyFollowupOrigin } from "@/lib/study-followup"

export function StudyFollowupLink({ report, onFollowup, disabled }: {
  report: ResearchReport; disabled: boolean; onFollowup: (origin: StudyFollowupOrigin) => void
}) {
  const { getClient } = useApplication()
  const [origin, setOrigin] = useState<StudyFollowupOrigin | null>(null)
  const [error, setError] = useState<string>()
  useEffect(() => {
    let mounted = true
    const api = getClient()
    if (!api?.get_study_reviews) return
    void unwrapDesktop(api.get_study_reviews({ run_id: report.view.run.run_id })).then(history => {
      const closing = history.reviews.find(review => review.review_id === report.events.at(-1)?.command.attempt_id)
      if (mounted) setOrigin(closing ? studyFollowupOrigin(report, closing) : null)
    }).catch(failure => { if (mounted) setError(desktopError(failure)) })
    return () => { mounted = false }
  }, [report, getClient])
  return <section aria-label="Linked follow-up">
    {origin && <><p>The closing review requests more analysis. Start a separate linked run with explicitly changed inputs.</p>
      <button type="button" className="secondary-button" disabled={disabled} onClick={() => onFollowup(origin)}>Prepare linked FX follow-up</button></>}
    {error && <p className="notice is-error" role="alert">{error}</p>}
  </section>
}
