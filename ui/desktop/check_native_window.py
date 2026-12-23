"""Exercise the real desktop renderer and trusted bridge on a build host."""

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

    def hidden_window(*args, **kwargs):
        return create_window(*args, **kwargs, hidden=True)

    def start_and_check(**kwargs):
        (window,) = webview.windows

        def check():
            try:
                if not window.events.loaded.wait(20):
                    raise RuntimeError("Bundled page failed to load")
                ready = Event()

                def receive(value):
                    observed["workspace"] = value
                    ready.set()

                window.evaluate_js(
                    """
                    new Promise((resolve) => {
                        const read = () => window.pywebview.api.get_workspace().then(resolve)
                        if (window.pywebview?.api?.get_workspace) read()
                        else window.addEventListener('pywebviewready', read, { once: true })
                    })
                    """,
                    callback=receive,
                )
                if not ready.wait(15):
                    raise RuntimeError("Workspace bridge did not reply")
                observed["renderer"] = webview.guilib.renderer
            except Exception as error:
                observed["error"] = str(error)
            finally:
                window.destroy()

        return start(check, **kwargs)

    with (
        TemporaryDirectory(prefix="HARNS native ") as temporary,
        patch.object(webview, "create_window", hidden_window),
        patch.object(webview, "start", start_and_check),
    ):
        exit_code = app.main(["--workspace", str(Path(temporary) / "Research Türk # %")])
    reply = observed.get("workspace") or {}
    if (
        exit_code
        or observed.get("renderer") != expected
        or reply.get("ok") is not True
        or reply["data"]["runtime"]["model_connected"] is not False
    ):
        raise RuntimeError(f"Native smoke failed for {expected}: {observed.get('error', observed)}")
    print(f"Native {expected} loaded the bundled page, called the workspace bridge and exited.")


if __name__ == "__main__":
    main()
