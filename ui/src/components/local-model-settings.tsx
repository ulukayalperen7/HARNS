import { useCallback, useEffect, useRef, useState } from "react"
import { RefreshCw } from "lucide-react"
import { desktopError, getDesktopBridge, onDesktopReady, unwrapDesktop } from "@/lib/desktop"
import type { LocalModelSettings } from "@/lib/local-model-settings"

function formatBytes(bytes: number) {
  if (bytes >= 1_000_000_000) return `${(bytes / 1_000_000_000).toFixed(2)} GB`
  return `${(bytes / 1_000_000).toFixed(bytes < 1_000_000 ? 1 : 0)} MB`
}

function connectionLabel(settings: LocalModelSettings) {
  if (settings.connected === null) return "Status pending"
  if (!settings.connected) return "Disconnected"
  const count = settings.advertised_models
  return `Connected · ${count} advertised ${count === 1 ? "model" : "models"}`
}

const startLabels = { stopped: "Stopped", starting: "Starting", running: "Running", failed: "Start failed" }

export function LocalModelSettingsPanel() {
  const [settings, setSettings] = useState<LocalModelSettings | null>(null)
  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState<"check" | "install" | "start" | null>(null)
  const [error, setError] = useState("")
  const action = useRef(false)

  const checkStatus = useCallback(async () => {
    const bridge = getDesktopBridge()
    if (!bridge || action.current) return
    action.current = true
    setBusy("check")
    try {
      setSettings(await unwrapDesktop(bridge.get_local_model_settings()))
      setError("")
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      action.current = false
      setBusy(null)
    }
  }, [])

  useEffect(() => {
    const initial = window.setTimeout(() => void checkStatus(), 0)
    const unsubscribe = onDesktopReady(() => void checkStatus())
    return () => { window.clearTimeout(initial); unsubscribe() }
  }, [checkStatus])

  const monitoring = Boolean(settings?.phase || settings?.start_state === "starting" || settings?.connected === null)
  useEffect(() => {
    if (!monitoring) return
    const timer = window.setInterval(() => void checkStatus(), 1_000)
    return () => window.clearInterval(timer)
  }, [monitoring, checkStatus])

  async function install() {
    const bridge = getDesktopBridge()
    if (!bridge || !consent || action.current) return
    action.current = true
    setBusy("install")
    setConsent(false)
    setError("")
    let failureMessage = ""
    try {
      setSettings(await unwrapDesktop(bridge.install_local_model({ consent: true })))
    } catch (failure) {
      failureMessage = desktopError(failure)
    } finally {
      action.current = false
      setBusy(null)
      if (failureMessage) {
        await checkStatus()
        setError(failureMessage)
      }
    }
  }

  async function start() {
    const bridge = getDesktopBridge()
    if (!bridge || action.current) return
    action.current = true
    setBusy("start")
    setError("")
    let failureMessage = ""
    try {
      await unwrapDesktop(bridge.start_local_model())
    } catch (failure) {
      failureMessage = desktopError(failure)
    } finally {
      action.current = false
      setBusy(null)
      await checkStatus()
      if (failureMessage) setError(failureMessage)
    }
  }

  return <section className="surface" aria-labelledby="local-model-heading">
    <div className="section-heading">
      <h2 id="local-model-heading">Local model</h2>
      <button className="secondary-button" disabled={busy !== null || !getDesktopBridge()} onClick={() => void checkStatus()}>
        <RefreshCw size={14} aria-hidden="true" /> Check model status
      </button>
    </div>
    {!settings && <p>{busy === "check" ? "Checking the managed model…" : "Open the native app to manage the local model."}</p>}
    {settings && <>
      <div className="model-summary">
        <strong>{settings.model_id.split("/").at(-1)}</strong>
        <span className={settings.connected ? "ready-label" : ""}>{settings.connected ? "Ready for chat" : settings.offline_ready ? "Installed on this device" : "Setup required"}</span>
      </div>
      <details className="settings-details"><summary>Model and runtime details</summary>
      <dl className="detail-grid">
        <div>
          <dt>{settings.installed_bytes === null ? "Available model" : "Installed model"}</dt>
          <dd>{settings.model_id}</dd>
        </div>
        <div><dt>Model size</dt><dd>{formatBytes(settings.installed_bytes ?? settings.model_bytes)}</dd></div>
        <div><dt>Revision</dt><dd><code className="source-id" style={{ overflowWrap: "anywhere" }}>{settings.revision}</code></dd></div>
        <div><dt>Runtime</dt><dd>MLX-LM {settings.runtime_version}</dd></div>
        <div><dt>Offline readiness</dt><dd>{settings.offline_ready ? "Files ready for offline startup" : "Setup required"}</dd></div>
        <div><dt>Managed startup</dt><dd>{busy === "start" ? "Starting" : startLabels[settings.start_state]}</dd></div>
        <div><dt>MLX loopback</dt><dd>{connectionLabel(settings)}</dd></div>
      </dl>
      </details>
      {settings.offline_ready && !settings.connected && settings.start_state !== "starting" && <div className="form-actions">
        <button className="secondary-button" disabled={busy !== null} onClick={() => void start()}>
          {settings.start_error ? "Retry startup" : "Start local model"}
        </button>
      </div>}
      {settings.phase && <div role="status">
        <label>{settings.phase} · {formatBytes(settings.downloaded_bytes)} of {formatBytes(settings.download_bytes)}
          <progress value={settings.downloaded_bytes} max={settings.download_bytes} style={{ display: "block", width: "100%" }} />
        </label>
      </div>}
      {settings.readiness_error && !settings.phase && (!settings.can_install || settings.repair_available) && <p>{settings.readiness_error}</p>}
      {settings.can_install && !settings.phase && <div>
        <p>Install this managed model on Apple Silicon. Setup can download up to {formatBytes(settings.download_bytes)} over the internet.</p>
        <label className="check"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} /> Allow HARNS to download the pinned runtime and model files.</label>
        <div className="form-actions">
          <button className="secondary-button" disabled={!consent || busy !== null} onClick={() => void install()}>
            {settings.install_error ? "Retry download and install" : settings.repair_available ? "Repair model installation" : "Download and install"}
          </button>
        </div>
      </div>}
      {(settings.install_error || settings.start_error) && <p className="notice is-warning" role="alert">{settings.install_error || settings.start_error}</p>}
    </>}
    {error && error !== settings?.start_error && <p className="notice is-warning" role="alert">{error}</p>}
  </section>
}
