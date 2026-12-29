"""Startup contract tests without a GUI or installed HARNS core."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

SPEC = importlib.util.spec_from_file_location("desktop_app", Path(__file__).with_name("app.py"))
app = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(app)


class StartupTests(unittest.TestCase):
    def test_asset_location_is_bundled_or_development_only(self):
        with patch.object(sys, "frozen", False, create=True):
            self.assertEqual(
                app.asset_path(), Path(app.__file__).resolve().parents[1] / "dist/index.html"
            )
        with (
            patch.object(sys, "frozen", True, create=True),
            patch.object(sys, "_MEIPASS", "/bundle", create=True),
        ):
            self.assertEqual(app.asset_path(), Path("/bundle/ui/index.html"))

    def test_missing_ui_does_not_initialize_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / "research"
            with (
                patch.object(app, "asset_path", return_value=Path(temporary) / "missing.html"),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(app.main(["--check", "--workspace", str(workspace)]), 1)
            self.assertFalse(workspace.exists())

    def test_gui_uses_nonpersistent_webview(self):
        with tempfile.TemporaryDirectory() as temporary:
            assets = Path(temporary) / "index.html"
            assets.write_text("<html></html>")
            workspace = Path(temporary) / "workspace"
            module = ModuleType("harns.interfaces.desktop_api")
            closed = []
            module.DesktopAPI = lambda *args, **kwargs: SimpleNamespace(
                _workspace=workspace,
                _close=lambda: closed.append(True),
            )
            webview = ModuleType("webview")
            starts = []
            windows = []

            def create_window(*args, **kwargs):
                windows.append(kwargs)
                return SimpleNamespace(expose=lambda *methods: None)

            webview.create_window = create_window
            webview.start = lambda **kwargs: starts.append(kwargs)
            with (
                patch.object(app, "asset_path", return_value=assets),
                patch.object(app, "native_webview", return_value=("edgechromium", "edgechromium")),
                patch.object(app, "expose_bridge"),
                patch.object(
                    app,
                    "serve_assets",
                    return_value=contextlib.nullcontext("http://127.0.0.1:12345/index.html"),
                ),
                patch.dict(
                    sys.modules, {"harns.interfaces.desktop_api": module, "webview": webview}
                ),
            ):
                self.assertEqual(app.main(["--workspace", str(workspace)]), 0)
            self.assertEqual(
                starts, [{"gui": "edgechromium", "http_server": False, "private_mode": True}]
            )
            self.assertEqual(windows[0]["url"], "http://127.0.0.1:12345/index.html")
            self.assertEqual(closed, [True])

    def test_renderer_fallback_stops_before_initializing_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / "workspace"
            assets = Path(temporary) / "index.html"
            assets.touch()
            with (
                patch.object(app, "asset_path", return_value=assets),
                patch.object(app, "native_webview", return_value=("edgechromium", "mshtml")),
                patch.object(app, "_startup_error", return_value=1) as failure,
                patch.dict(sys.modules, {"webview": ModuleType("webview")}),
            ):
                self.assertEqual(app.main(["--workspace", str(workspace)]), 1)
            self.assertEqual(failure.call_args.args[1], "webview_unavailable")
            self.assertFalse(workspace.exists())

    def test_check_reports_unusable_workspace_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as temporary:
            assets = Path(temporary) / "index.html"
            assets.touch()
            output = io.StringIO()
            with (
                patch.object(app, "asset_path", return_value=assets),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(app.main(["--check", "--workspace", str(assets)]), 1)
            self.assertEqual(
                json.loads(output.getvalue())["error"]["code"], "workspace_unavailable"
            )

    def test_bridge_methods_require_the_bundled_entry_page(self):
        url = "http://127.0.0.1:12345/index.html"
        window = SimpleNamespace(expose=Mock(), get_current_url=Mock(return_value=url))
        called = Mock(return_value={"ok": True})

        def action():
            return called()

        api = SimpleNamespace(**dict.fromkeys(app._BRIDGE_METHODS, action))
        studies = SimpleNamespace(**dict.fromkeys(app._REMOTE_METHODS, action))
        providers = SimpleNamespace(**dict.fromkeys(app._PROVIDER_METHODS, action))
        app.expose_bridge(window, url, api, studies, providers)
        handlers = (window.expose.call_args.args[0], *window.expose.call_args.args[-4:])
        for handler in handlers:
            self.assertTrue(handler()["ok"])
        for foreign in (
            None,
            "https://example.test/index.html",
            "http://127.0.0.1:12346/index.html",
            "http://127.0.0.1:12345/other.html",
        ):
            with self.subTest(foreign=foreign):
                window.get_current_url.return_value = foreign
                for handler in handlers:
                    self.assertEqual(handler()["error"]["code"], "bridge_origin")
        self.assertEqual(called.call_count, len(handlers))

    def test_webkit_api_initialization_and_replies_avoid_dynamic_code(self):
        evaluate = Mock()
        run = Mock()
        reply = Mock()
        window = SimpleNamespace(evaluate_js=evaluate, run_js=run)
        app.configure_webkit_bridge(window, reply)
        bootstrap = "window.pywebview = {" + app._PYWEBVIEW_DYNAMIC_METHOD
        window.run_js(bootstrap)
        run.assert_called_once_with("window.pywebview = {" + app._PYWEBVIEW_STATIC_METHOD)
        run.reset_mock()
        script = """window.pywebview._returnValuesCallbacks["get_workspace"]["request"]({})"""
        window.evaluate_js(script)
        reply.assert_called_once_with(script)
        evaluate.assert_not_called()
        window.evaluate_js("document.title")
        evaluate.assert_called_once_with("document.title", None)

    def test_webkit_reply_checks_the_current_page_on_the_native_thread(self):
        url = "http://127.0.0.1:12345/index.html"
        native_url = Mock(return_value=SimpleNamespace(absoluteString=lambda: url))
        webview = SimpleNamespace(URL=native_url, evaluateJavaScript_completionHandler_=Mock())
        instances = {"main": SimpleNamespace(webview=webview)}
        cocoa = SimpleNamespace(BrowserView=SimpleNamespace(instances=instances))
        dispatcher = Mock()
        with patch.dict(
            sys.modules,
            {
                "PyObjCTools": SimpleNamespace(AppHelper=SimpleNamespace(callAfter=dispatcher)),
                "webview.platforms.cocoa": cocoa,
            },
        ):
            app.post_webkit_reply(SimpleNamespace(uid="main"), url, "reply")
        deliver = dispatcher.call_args.args[0]
        webview.evaluateJavaScript_completionHandler_.assert_not_called()
        deliver()
        webview.evaluateJavaScript_completionHandler_.assert_called_once_with("reply", None)
        native_url.return_value = SimpleNamespace(absoluteString=lambda: "https://example.test/")
        deliver()
        instances.clear()
        deliver()
        webview.evaluateJavaScript_completionHandler_.assert_called_once()

    def test_check_returns_actual_api_status_without_gui_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            assets = Path(temporary) / "index.html"
            assets.write_text("<html></html>")
            workspace = Path(temporary) / "workspace"
            result = {
                "ok": True,
                "data": {
                    "snapshots": [],
                    "runs": [],
                    "runtime": {"local": True, "model_connected": False},
                },
            }
            module = ModuleType("harns.interfaces.desktop_api")
            calls = []
            module.DesktopAPI = lambda path, **kwargs: (
                calls.append(path),
                SimpleNamespace(get_workspace=lambda: result, _close=lambda: None),
            )[1]
            output = io.StringIO()
            with (
                patch.object(app, "asset_path", return_value=assets),
                patch.dict(sys.modules, {"harns.interfaces.desktop_api": module, "webview": None}),
                contextlib.redirect_stdout(output),
            ):
                self.assertEqual(app.main(["--check", "--workspace", str(workspace)]), 0)
            self.assertEqual(calls, [workspace.resolve()])
            self.assertEqual(
                json.loads(output.getvalue()),
                {"assets": str(assets), "workspace": str(workspace.resolve()), **result},
            )


if __name__ == "__main__":
    unittest.main()
