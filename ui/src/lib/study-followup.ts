import type { ResearchReport, StoredStudyReview, StudyFollowupOrigin } from "./desktop"

export function studyFollowupOrigin(report: ResearchReport, review: StoredStudyReview): StudyFollowupOrigin | null {
  const run = report.view.run
  const closing = report.events.at(-1)?.command
  const artifact = closing?.artifact
  if (run.state !== "CLOSED" || closing?.target !== "CLOSED"
    || review.run_id !== run.run_id || review.review_id !== closing.attempt_id
    || review.disposition !== "REQUEST_MORE_ANALYSIS"
    || !artifact || typeof artifact !== "object" || Array.isArray(artifact)
    || typeof artifact.key !== "string" || typeof artifact.digest !== "string"
    || typeof artifact.size !== "number") return null
  return { follow_up: { parent_run_id: review.run_id, parent_review_id: review.review_id,
    closure: { key: artifact.key, digest: artifact.digest, size: artifact.size } } }
}
