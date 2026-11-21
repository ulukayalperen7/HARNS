// Exercise the rendered React controls in the production pywebview window.
window.submitStudyForm = async function(kind, request) {
  const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
  const visible = node => node && node.getClientRects().length && !node.matches(":disabled")
  async function waitFor(description, find) {
    const end = Date.now() + 90000
    while (Date.now() < end) {
      const result = find()
      if (result) return result
      await delay(100)
    }
    throw Error("Control unavailable: " + description)
  }
  async function click(text) {
    const element = await waitFor(text, () => [...document.querySelectorAll("button")].find(node =>
      visible(node) && node.textContent.trim() === text))
    element.click()
    await delay(40)
  }
  function findControl(label) {
    for (const node of document.querySelectorAll("label")) {
      const control = node.control
      if (visible(control) && node.textContent.trim().startsWith(label)) return control
    }
  }
  async function field(label, value) {
    const control = await waitFor(label, () => {
      const input = findControl(label)
      if (!input) return false
      if (input instanceof HTMLSelectElement && !Array.from(input.options).some(option => option.value === value && !option.disabled)) return false
      return input
    })
    if (control.type === "checkbox") {
      if (control.checked !== value) control.click()
    } else {
      // Native setter and bubbling events follow the same React input path as editing.
      Object.getOwnPropertyDescriptor(Object.getPrototypeOf(control), "value").set.call(control, String(value))
      control.dispatchEvent(new Event("input", { bubbles: true }))
      control.dispatchEvent(new Event("change", { bubbles: true }))
    }
    await delay(40)
  }

  const modes = {
    weekday: ["New weekday calculation", "Run weekday study"],
    technical: ["New technical calculation", "Run technical study"],
    "catch-up": ["New catch-up calculation", "Run catch-up study"],
    "disclosure-reaction": ["New disclosure reaction", "Run disclosure reaction"],
    "fx-stock": ["New FX and stock calculation", "Run FX and stock study"],
  }
  await click("New study")
  await click(modes[kind][0])
  const p = request.parameters
  if (kind === "weekday" || kind === "technical") {
    await field("Price snapshot", request.snapshot_id)
    await field("Study start", p.start)
    await field("Out-of-sample start", p.split)
    await field("Analysis cutoff", p.as_of)
    if (kind === "weekday") {
      await field("Cost per side", p.per_side_cost_bps)
    } else {
      await field("Forward horizons", p.horizons.join(", "))
      await field("High-volume ratio", p.high_volume_ratio)
      await field("Minimum sample", p.min_sample)
      await field("KAMA persistence", p.persistence)
    }
    await field("Allow descriptive analysis", request.descriptive)
  } else if (kind === "catch-up") {
    for (const id of request.snapshot_ids) await field("Add a retained price snapshot", id)
    await field("Study start", p.start)
    await field("Analysis cutoff", p.as_of)
    await field("Out-of-sample start", p.split || "")
    await field("Lag threshold", p.lag_threshold)
    await field("Reference median", p.reference)
    await field("Allow descriptive analysis", request.descriptive)
  } else if (kind === "fx-stock") {
    await field("Equity price snapshot", request.snapshot_id)
    await field("Allow descriptive analysis", request.descriptive)
    await click("Refresh context")
    await field("FX context report", request.macro_context.key)
    if (request.macro_bundle) await field("Macro bundle", request.macro_bundle.key)
    if (request.context_selection) await field("Observed claims", request.context_selection.key)
    await field("Study start", p.start)
    await field("FX currency", p.currency)
    await field("Minimum pairs", p.minimum_pairs)
    if (request.descriptive) {
      await field("Assumed full-day close", p.assumed_full_close_time)
      await field("Assumed half-day close", p.assumed_half_close_time)
    }
  } else {
    await field("Stock snapshot", request.snapshot_ids[0])
    await field("Index snapshot", request.snapshot_ids[1])
    for (const id of request.snapshot_ids.slice(2)) await field("Add a sector peer snapshot", id)
    for (const ref of request.disclosure_refs) await field("Add a retained disclosure", ref.key)
    if (request.issuer_evidence.length) throw Error("This form rehearsal requires unbound filing inputs")
    await field("Analysis cutoff timestamp", p.as_of)
    await field("Allow descriptive analysis", request.descriptive)
    if (request.descriptive) {
      await field("Assumed filing timezone", p.assumptions.publication_timezone)
      await field("Assumed full-day close", p.assumptions.full_close)
      await field("Assumed half-day close", p.assumptions.half_close)
    }
  }
  await click(modes[kind][1])
  const invalid = [...document.querySelectorAll("form input:invalid, form select:invalid, form textarea:invalid")].filter(visible)
  if (invalid.length) throw Error("Invalid form input: " + invalid[0].labels?.[0]?.textContent + " " + invalid[0].validationMessage)
}
