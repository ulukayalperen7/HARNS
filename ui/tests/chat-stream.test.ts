import test from "node:test"
import assert from "node:assert/strict"
import { applyChatStreamEvents, completeChatTurn, createChatStreamState, type ChatMessage, type ChatReply } from "../src/lib/desktop.ts"

const reply: ChatReply = { message: "Retained final answer", model: "local", tool_calls: [{ name: "inspect_run", arguments: {}, result: {} }], cited_run_ids: ["retained-run"], unverified: true }
const history: ChatMessage[] = [{ role: "user", content: "Prior question" }, { role: "assistant", content: "Prior answer" }]

test("reset removes intermediate model-turn text while preserving observed tools", () => {
  const state = applyChatStreamEvents(createChatStreamState("active"), "active", [
    { type: "delta", text: "Inspecting " }, { type: "tool", name: "inspect_run" },
    { type: "reset" }, { type: "delta", text: "Final " }, { type: "delta", text: "answer" },
  ])
  assert.equal(state.text, "Final answer")
  assert.deepEqual(state.tools, ["inspect_run"])
  assert.equal(state.status, "active")
  assert.strictEqual(completeChatTurn(history, "Current prompt", state), history)
})

test("only done commits the paired prompt and authoritative complete reply", () => {
  const state = applyChatStreamEvents(createChatStreamState("active"), "active", [
    { type: "delta", text: "Partial text" }, { type: "done", result: reply },
  ])
  const completed = completeChatTurn(history, "Current prompt", state)
  assert.deepEqual(completed, [...history, { role: "user", content: "Current prompt" }, {
    role: "assistant", content: reply.message, tools: ["inspect_run"], runs: ["retained-run"],
  }])
  assert.equal(history.length, 2)
})

test("cancelled and failed partial replies never enter future model history", () => {
  for (const terminal of [{ type: "cancelled" } as const, { type: "error", message: "Abrupt EOF" } as const]) {
    const state = applyChatStreamEvents(createChatStreamState("active"), "active", [{ type: "delta", text: "Incomplete" }, terminal])
    assert.equal(state.text, "Incomplete")
    assert.strictEqual(completeChatTurn(history, "Uncommitted prompt", state), history)
    assert.equal(state.result, null)
  }
})

test("Stop requested before a queued done result prevents history commit", () => {
  const stopping = { ...createChatStreamState("active"), text: "Partial", cancelRequested: true }
  const state = applyChatStreamEvents(stopping, "active", [{ type: "done", result: reply }])
  assert.equal(state.status, "cancelled")
  assert.equal(state.result, null)
  assert.strictEqual(completeChatTurn(history, "Uncommitted prompt", state), history)
})

test("stale generation events and events after a terminal result are ignored", () => {
  const active = createChatStreamState("replacement")
  assert.strictEqual(applyChatStreamEvents(active, "cancelled-predecessor", [{ type: "done", result: reply }]), active)
  const failed = applyChatStreamEvents(active, "replacement", [{ type: "error", message: "Failure" }])
  assert.strictEqual(applyChatStreamEvents(failed, "replacement", [{ type: "done", result: reply }]), failed)
  assert.strictEqual(completeChatTurn(history, "Uncommitted prompt", failed), history)
})
