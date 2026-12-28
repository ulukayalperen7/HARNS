import { useEffect, useRef, useState, type FormEvent } from "react"
import { useApplication } from "@/lib/application-client"
import { desktopError, providerLabels, unwrapDesktop, type ProviderSettings } from "@/lib/desktop"

function ProviderForm({ profile, onChange }: { profile: ProviderSettings; onChange: (profiles: ProviderSettings[]) => void }) {
  const { getClient } = useApplication()
  const [model, setModel] = useState(profile.model)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")
  const key = useRef<HTMLInputElement>(null)
  const label = providerLabels[profile.provider]

  async function update(event?: FormEvent) {
    event?.preventDefault()
    const client = getClient()
    const apiKey = event ? key.current?.value.trim() || null : null
    if (key.current) key.current.value = ""
    setMessage("")
    setError("")
    setBusy(true)
    try {
      if (event && client?.save_provider_settings) {
        onChange(await unwrapDesktop(client.save_provider_settings({ provider: profile.provider, model: model.trim(), api_key: apiKey })))
        setMessage("Settings saved.")
      } else if (!event && client?.remove_provider_credential) {
        onChange(await unwrapDesktop(client.remove_provider_credential({ provider: profile.provider })))
        setMessage("API key removed.")
      } else {
        throw new Error("Provider settings require the native app.")
      }
    } catch (failure) {
      setError(desktopError(failure))
    } finally {
      setBusy(false)
    }
  }

  return <form onSubmit={event => void update(event)} className="surface">
    <div className="section-heading">
      <h3>{label}</h3>
      <span>{!profile.credential_store_available ? "Credential store unavailable" : profile.credential_configured ? "Key saved" : "No key saved"}</span>
    </div>
    <div className="form-grid">
      <label className="field"><span>Model ID</span><input required maxLength={128} value={model} onChange={event => setModel(event.target.value)} disabled={busy} /><small>Use a model available to your account that supports structured outputs.</small></label>
      <label className="field"><span>{profile.credential_configured ? "Replace API key" : "API key"}</span><input ref={key} type="password" autoComplete="off" spellCheck={false} maxLength={512} disabled={busy} /><small>Saved to your OS credential store.</small></label>
    </div>
    <div className="form-actions">
      <button className="secondary-button" type="submit" disabled={busy || !model.trim()}>Save {label}</button>
      {profile.credential_configured && <button className="text-button" type="button" disabled={busy} onClick={() => void update()}>Remove {label} key</button>}
    </div>
    <small>Workspace usage · {profile.input_tokens.toLocaleString()} input tokens · {profile.output_tokens.toLocaleString()} output tokens</small>
    {message && <p role="status">{message}</p>}
    {error && <p className="notice is-warning" role="alert">{error}</p>}
  </form>
}

export function ProviderSettingsPanel() {
  const { getClient, onReady } = useApplication()
  const [profiles, setProfiles] = useState<ProviderSettings[] | null>(null)
  const [error, setError] = useState("")

  async function refresh() {
    const client = getClient()
    if (!client?.get_provider_settings) return
    try {
      setProfiles(await unwrapDesktop(client.get_provider_settings()))
      setError("")
    } catch (failure) {
      setError(desktopError(failure))
    }
  }

  useEffect(() => {
    let current = true
    async function load() {
      const client = getClient()
      if (!client?.get_provider_settings) return
      try {
        const next = await unwrapDesktop(client.get_provider_settings())
        if (current) setProfiles(next)
      } catch (failure) {
        if (current) setError(desktopError(failure))
      }
    }
    void load()
    const detach = onReady(() => void load())
    return () => { current = false; detach() }
  }, [getClient, onReady])

  return <section className="surface" aria-labelledby="provider-settings-title">
    <div className="section-heading"><h2 id="provider-settings-title">AI providers</h2><button type="button" className="secondary-button" onClick={() => void refresh()} disabled={!getClient()?.get_provider_settings}>Refresh usage</button></div>
    <p>Optional for research. The Assistant asks before sending a question or selected report measurements to an external provider.</p>
    {error && <p className="notice is-warning" role="alert">{error}</p>}
    {profiles ? profiles.map(profile => <ProviderForm key={profile.provider} profile={profile} onChange={setProfiles} />) : <p role="status">{getClient()?.get_provider_settings && !error ? "Loading provider settings…" : "Provider settings are available in the native app."}</p>}
  </section>
}
