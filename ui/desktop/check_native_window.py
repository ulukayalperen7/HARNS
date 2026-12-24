"""Exercise the real desktop renderer and trusted bridge on a build host."""

import faulthandler
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

import app
import webview


def main() -> None:
    expected = {"darwin": "wkwebview", "win32": "edgechromium"}[sys.platform]
    create_window = webview.create_window
    start = webview.start
    observed = {}
    ready = Event()

    def report_smoke_result(has_root, workspace):
        observed["has_root"] = has_root
        observed["workspace"] = workspace
        ready.set()

    def observed_window(*args, **kwargs):
        window = create_window(*args, **kwargs, hidden=sys.platform == "win32")
        window.expose(report_smoke_result)
        return window

    def start_and_check(**kwargs):
        (window,) = webview.windows

        def check():
            try:
                if not window.events.loaded.wait(20):
                    raise RuntimeError("Bundled page failed to load")
                # WKWebView enforces the bundled page's CSP against eval().
                window.run_js(
                    """
                    window.pywebview.api.get_workspace().then((reply) =>
                        window.pywebview.api.report_smoke_result(
                            Boolean(document.querySelector('#root')), reply
                        )
                    )
                    """
                )
                if not ready.wait(15):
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
    if (
        exit_code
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
