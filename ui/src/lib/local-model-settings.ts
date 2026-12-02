export type LocalModelSettings = {
  managed_chat?: boolean
  model_id: string
  revision: string
  runtime_version: string
  model_bytes: number
  download_bytes: number
  installed_bytes: number | null
  offline_ready: boolean
  platform_supported: boolean
  can_install: boolean
  repair_available: boolean
  connected: boolean | null
  advertised_models: number
  start_state: "stopped" | "starting" | "running" | "failed"
  phase: string | null
  downloaded_bytes: number
  install_error: string | null
  start_error: string | null
  readiness_error: string | null
}
