"""Exercise the real desktop renderer and trusted bridge on a build host."""

import faulthandler
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest.mock import patch

import app
import webview


def main() -> None:
    expected = {"darwin": "wkwebview", "win32": "edgechromium"}[sys.platform]
    create_window = webview.create_window
    start = webview.start
    observed = {}

    def observed_window(*args, **kwargs):
        return create_window(*args, **kwargs, hidden=sys.platform == "win32")

    def start_and_check(**kwargs):
        (window,) = webview.windows

        def check():
            try:
                if not window.events.loaded.wait(20):
                    raise RuntimeError("Bundled page failed to load")
                # WKWebView enforces the bundled page's CSP against eval().
                window.run_js(
                    """
                    void Promise.all([
                        window.pywebview.api.get_workspace(),
                        window.pywebview.api.get_provider_settings(),
                        window.pywebview.api.get_asset_catalog(),
                        window.pywebview.api.get_market_data_access(),
                        window.pywebview.api.get_fx_catalog({refresh: false}),
                    ]).then(([workspace, providers, markets, marketAccess, fx]) => {
                        window.__harnsSmokeReply = JSON.stringify({
                            has_root: Boolean(document.querySelector('#root')),
                            workspace,
                            providers,
                            markets,
                            marketAccess,
                            fx
                        })
                    }).catch((error) => {
                        window.__harnsSmokeReply = JSON.stringify({error: String(error)})
                    })
                    """
                )
                # Read the resolved result without creating another bridge call
                # whose reply could arrive while the window is closing.
                deadline = monotonic() + 15
                while monotonic() < deadline:
                    reply = window.run_js("window.__harnsSmokeReply ?? null")
                    if isinstance(reply, str):
                        observed.update(json.loads(reply))
                        break
                    sleep(0.1)
                else:
                    state = window.run_js(
                        """JSON.stringify({
                            hasRoot: Boolean(document.querySelector('#root')),
                            api: typeof window.pywebview?.api?.get_workspace
                        })"""
                    )
                    raise RuntimeError(f"Workspace bridge did not reply ({state})")
                observed["renderer"] = webview.guilib.renderer
            except Exception as error:
                observed["error"] = str(error)
            finally:
                window.destroy()

        return start(check, **kwargs)

    with (
        TemporaryDirectory(prefix="HARNS native ") as temporary,
        patch.object(webview, "create_window", observed_window),
        patch.object(webview, "start", start_and_check),
    ):
        exit_code = app.main(["--workspace", str(Path(temporary) / "Research Türk # %")])
    reply = observed.get("workspace") or {}
    providers = observed.get("providers") or {}
    markets = observed.get("markets") or {}
    market_access = observed.get("marketAccess") or {}
    fx = observed.get("fx") or {}
    profiles = providers.get("data") or []
    if (
        providers.get("ok") is not True
        or {profile["provider"] for profile in profiles} != {"openai", "anthropic"}
        or any(profile["model"] or profile["credential_configured"] for profile in profiles)
        or markets.get("ok") is not True
        or markets["data"]["selection_semantics"] != "workspace_market_registry"
        or market_access.get("ok") is not True
        or market_access["data"]["twelve_data_configured"] is not False
        or fx.get("ok") is not True
        or fx["data"]["listings"] != []
        or exit_code
        or observed.get("renderer") != expected
        or observed.get("has_root") is not True
        or reply.get("ok") is not True
        or reply["data"]["runtime"]["model_connected"] is not False
    ):
        raise RuntimeError(f"Native smoke failed for {expected}: {observed.get('error', observed)}")
    print(f"Native {expected} loaded the bundled page, called the workspace bridge and exited.")


if __name__ == "__main__":
    faulthandler.dump_traceback_later(50, exit=True)
    main()
