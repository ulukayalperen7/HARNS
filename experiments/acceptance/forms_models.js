// Click the native inspector, commit its evidence and generate an interpretation.
window.interpretStudy = async function(runId) {
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
  async function waitFor(description, find, timeout = 120000) {
    window.studyStep = description
    const end = Date.now() + timeout
    while (Date.now() < end) {
      const result = find()
      if (result) return result
      if (window.studyJsError) throw Error(window.studyJsError)
      const failure = document.querySelector(".retained-study-evidence [role=alert]")
      if (failure) throw Error(description + ": " + failure.textContent)
      await delay(100)
    }
    const alert = document.querySelector(".retained-study-interpretation [role=alert]")?.textContent
    throw Error(description + " unavailable " + (alert || document.querySelector(".retained-study-evidence")?.textContent.slice(0, 300) || document.body.innerText.slice(-300)))
  }
  async function click(label, scope = document) {
    const el = await waitFor(label, () => [...scope.querySelectorAll("button")].find(node =>
      (node.textContent.trim() === label || node.getAttribute("aria-label") === label) &&
      node.getClientRects().length && !node.disabled && node.getAttribute("aria-disabled") !== "true"))
    el.click()
  }
  window.addEventListener("error", event => {window.studyJsError = event.message || "JavaScript error"}, {once:true})
  await click("History")
  await click("Open report for run " + runId)
  await waitFor("selected run", () => document.querySelector("#inspector-title")?.parentElement?.querySelector(".source-id")?.textContent === runId)
  await click("Commit study evidence")
  const panel = await waitFor("interpretation panel", () => document.querySelector(".retained-study-interpretation"))
  await click("Generate local interpretation", panel)
  const outcome = await waitFor("model outcome", () => {
    const attempt = panel.querySelector("details")
    if (!attempt) return null
    const fields = Object.fromEntries([...attempt.querySelectorAll("dl > div")].map(row =>
      [row.querySelector("dt")?.textContent, row.querySelector("dd")?.textContent]))
    return {attempt: fields.Attempt, arm:fields["Study model"], request:fields["Request SHA-256"],
      status: panel.querySelector("[role=status]")?.textContent}
  }, 360000)
  return outcome
}
