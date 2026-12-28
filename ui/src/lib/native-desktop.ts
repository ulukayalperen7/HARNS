import type { ApplicationTransport } from "./application-client"
import type { DesktopBridge } from "./desktop"

declare global { interface Window { pywebview?: { api?: DesktopBridge } } }

function getClient(): DesktopBridge | null {
  const api = window.pywebview?.api
  return api && typeof api.prepare_study_operation === "function" && typeof api.execute_study_operation === "function" && typeof api.get_study_operation === "function" && typeof api.list_study_operations === "function" && typeof api.cancel_study_operation === "function" && typeof api.get_client_config === "function" && typeof api.get_chat_status === "function" && typeof api.get_chat_model_preference === "function" && typeof api.set_chat_model_preference === "function" && typeof api.list_chat_conversations === "function" && typeof api.create_chat_conversation === "function" && typeof api.get_chat_conversation === "function" && typeof api.rename_chat_conversation === "function" && typeof api.set_chat_conversation_context === "function" && typeof api.chat === "function" && typeof api.start_chat_stream === "function" && typeof api.read_chat_stream === "function" && typeof api.cancel_chat_stream === "function" && typeof api.get_workspace === "function" && typeof api.start_weekday === "function" && typeof api.start_technical === "function" && typeof api.inspect_run === "function" && typeof api.review_scenario === "function" && typeof api.capture_prices === "function" && typeof api.quarantine_prices === "function" ? api : null
}
function onReady(listener: () => void): () => void {
  window.addEventListener("pywebviewready", listener)
  return () => window.removeEventListener("pywebviewready", listener)
}
export const nativeDesktopTransport: ApplicationTransport = { getClient, onReady }
