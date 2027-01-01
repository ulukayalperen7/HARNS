"""Native HARNS host for the bundled local research interface."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urldefrag

from assets_server import serve_assets


def asset_path() -> Path:
    """Select only the UI distributed with this launcher."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "ui" / "index.html"
    return Path(__file__).resolve().parents[1] / "dist" / "index.html"


def workspace_path(override: Path | None) -> Path:
    if override is not None:
        return override.expanduser().resolve()
    from harns.config import default_workspace

    return default_workspace()


def bundled_page(current_url: str | None, entry_url: str) -> bool:
    return current_url is not None and urldefrag(current_url).url == entry_url


_PYWEBVIEW_DYNAMIC_METHOD = """nestedObject[functionName] = new Function(
        sanitize_params(params),
        funcBody
      );"""
_PYWEBVIEW_STATIC_METHOD = """const name = funcName;
      nestedObject[functionName] = function (...args) {
        const id = String(Math.random()).substring(2);
        return new Promise((resolve, reject) => {
          window.pywebview._checkValue(name, resolve, reject, id);
          window.pywebview._jsApiCallback(name, args, id);
        });
      };"""


def post_webkit_reply(window, entry_url: str, script: str) -> None:
    from PyObjCTools import AppHelper
    from webview.platforms.cocoa import BrowserView

    def deliver():
        browser = BrowserView.instances.get(window.uid)
        if browser:
            page = browser.webview.URL()
            if page is not None and bundled_page(str(page.absoluteString()), entry_url):
                browser.webview.evaluateJavaScript_completionHandler_(script, None)

    # Validate the destination and send on the native UI thread. Waiting for a
    # callback here can keep a bridge worker alive when its window closes.
    AppHelper.callAfter(deliver)


def configure_webkit_bridge(window, reply) -> None:
    run = window.run_js
    evaluate = window.evaluate_js

    def run_js(script):
        # Use the same native message path without compiling code from a string.
        if "window.pywebview = {" in script:
            script = script.replace(_PYWEBVIEW_DYNAMIC_METHOD, _PYWEBVIEW_STATIC_METHOD)
        return run(script)

    def evaluate_js(script, callback=None):
        # pywebview 6.2 wraps bridge replies in eval(), which WKWebView
        # rejects under the bundled page's content security policy.
        if callback is None and script.startswith("window.pywebview._returnValuesCallbacks["):
            return reply(script)
        return evaluate(script, callback)

    window.run_js = run_js
    window.evaluate_js = evaluate_js


def _startup_error(args: argparse.Namespace, code: str, message: str) -> int:
    if args.check:
        print(json.dumps({"ok": False, "error": {"code": code, "message": message}}))
    else:
        print(message, file=sys.stderr)
        if not args.mcp and not args.review_course:
            try:
                if sys.platform == "win32":
                    from ctypes import windll

                    windll.user32.MessageBoxW(None, message, "HARNS", 0x10)
                elif sys.platform == "darwin":
                    from AppKit import NSAlert

                    alert = NSAlert.alloc().init()
                    alert.setMessageText_("HARNS could not start")
                    alert.setInformativeText_(message)
                    alert.runModal()
            except Exception:
                pass  # The diagnostic was already written to stderr.
    return 1


def native_webview() -> tuple[str, str]:
    """The renderer names are exposed by the pinned pywebview backends."""
    if sys.platform == "win32":
        from webview.platforms import winforms

        return "edgechromium", winforms.renderer
    if sys.platform == "darwin":
        from webview.platforms import cocoa

        return "cocoa", cocoa.renderer
    raise RuntimeError("Unsupported desktop host")


# Publish only the bundled frontend's desktop bridge contract.
_BRIDGE_METHODS = (
    "add_research_holding",
    "cancel_chat_stream",
    "cancel_study_operation",
    "capture_prices",
    "import_market_prices",
    "retrieve_market_prices",
    "retrieve_licensed_market_prices",
    "get_market_data_access",
    "set_market_data_key",
    "chat",
    "close_study_run",
    "commit_study_evidence",
    "create_chat_conversation",
    "execute_study_operation",
    "get_asset_catalog",
    "get_fx_catalog",
    "get_fx_rates",
    "analyze_fx_reference",
    "replay_fx_reference",
    "get_fx_reports",
    "discover_market_instruments",
    "sync_market_registry",
    "get_asset_history",
    "get_asset_sources",
    "get_chat_conversation",
    "get_chat_model_preference",
    "get_chat_status",
    "get_client_config",
    "get_disclosure_catalog",
    "get_market_screener",
    "get_measurement_catalog",
    "get_measurement_summaries",
    "get_research_context_catalog",
    "get_research_portfolio",
    "get_study_evidence",
    "get_study_interpretation",
    "get_study_operation",
    "get_study_reviews",
    "get_workspace",
    "import_disclosure_input",
    "import_observed_context",
    "inspect_run",
    "list_chat_conversations",
    "list_study_operations",
    "prepare_study_followup",
    "prepare_study_operation",
    "quarantine_prices",
    "read_chat_stream",
    "record_study_review",
    "register_research_context",
    "remove_market_filter",
    "remove_research_holding",
    "rename_chat_conversation",
    "retain_issuer_manifest",
    "review_scenario",
    "save_market_filter",
    "select_observed_context",
    "set_asset_watched",
    "set_chat_conversation_context",
    "set_chat_model_preference",
    "start_chat_stream",
    "start_study_interpretation",
    "start_technical",
    "start_weekday",
    "value_research_holding",
    "verify_disclosure_input",
)
_REMOTE_METHODS = ("get_remote_study_options", "run_remote_study", "run_remote_chat")


_PROVIDER_METHODS = (
    "get_provider_settings",
    "save_provider_settings",
    "remove_provider_credential",
    "start_provider_stream",
)


def expose_bridge(window, entry_url, api, studies, providers):
    def guarded(method):
        def call(*args):
            if not bundled_page(window.get_current_url(), entry_url):
                return {
                    "ok": False,
                    "error": {"code": "bridge_origin", "message": "Untrusted page."},
                }
            return method(*args)

        call.__name__ = method.__name__
        return call

    window.expose(
        *(guarded(getattr(api, name)) for name in _BRIDGE_METHODS),
        *(guarded(getattr(studies, name)) for name in _REMOTE_METHODS),
        *(guarded(getattr(providers, name)) for name in _PROVIDER_METHODS),
    )


def main(argv: list[str] | None = None) -> int:
    from mcp_server import MCP_CAPABILITIES, run_server, tool_names

    parser = argparse.ArgumentParser(description="HARNS local desktop research")
    parser.add_argument("--workspace", type=Path, help="Trusted local workspace override")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check startup without a window")
    mode.add_argument("--mcp", action="store_true", help="Serve HARNS tools over MCP stdio")
    parser.add_argument(
        "--mcp-capability",
        choices=MCP_CAPABILITIES,
        action="append",
        default=[],
        help="Grant a capability to this MCP process. Repeat for each required capability.",
    )
    mode.add_argument(
        "--review-course", metavar="STUDY_ID", help="Review a completed course comparison locally"
    )
    args = parser.parse_args(argv)
    if args.mcp_capability and not args.mcp:
        parser.error("--mcp-capability requires --mcp")
    if args.review_course:
        from course_review import review_course

        return review_course(workspace_path(args.workspace), args.review_course)

    assets = asset_path()
    if not args.mcp and not assets.is_file():
        return _startup_error(
            args, "assets_missing", "HARNS bundled UI is missing. Build or reinstall HARNS."
        )
    from harns.interfaces.desktop_api import DesktopAPI

    if not args.check and not args.mcp:
        try:
            import webview

            gui, renderer = native_webview()
            if (gui, renderer) not in {("edgechromium", "edgechromium"), ("cocoa", "wkwebview")}:
                raise RuntimeError("Unsupported webview renderer")
        except Exception:
            message = (
                "HARNS requires the Microsoft Edge WebView2 Runtime. Install or repair it, "
                "then reopen HARNS."
                if sys.platform == "win32"
                else "HARNS could not load WKWebView. Check the macOS version and app installation."
            )
            return _startup_error(args, "webview_unavailable", message)

    window = None
    authenticate = None
    if not args.check and not args.mcp:
        if sys.platform == "darwin":
            from review_auth import authenticate_review

            authenticate = authenticate_review
        elif sys.platform == "win32":
            from windows_review_auth import windows_authenticator

            authenticate = windows_authenticator(lambda: window)
    mcp_command = (
        (sys.executable,)
        if getattr(sys, "frozen", False)
        else (sys.executable, str(Path(__file__).resolve()))
    )
    try:
        workspace = workspace_path(args.workspace)
        market_keys = None
        if not args.check and not args.mcp:
            from provider_credentials import NativeProviderCredentials

            market_keys = NativeProviderCredentials(workspace)
        api = DesktopAPI(
            workspace,
            mcp_command=(*mcp_command, "--mcp", "--workspace", str(workspace)),
            mcp_tools=tool_names(),
            authenticate_review=authenticate,
            market_keys=market_keys,
        )
    except (OSError, sqlite3.Error, ValueError):
        return _startup_error(
            args,
            "workspace_unavailable",
            "HARNS could not open the workspace. Check its location, permissions and database.",
        )
    try:
        if args.mcp:
            run_server(api, frozenset(args.mcp_capability))
            return 0
        if args.check:
            status = api.get_workspace()
            print(json.dumps({"assets": str(assets), "workspace": str(workspace), **status}))
            return 0 if status.get("ok") is True else 1

        from controlled_chat import ControlledStudyChat
        from provider_chat import ProviderChat

        with serve_assets(assets) as url:
            window = webview.create_window(
                "HARNS",
                url=url,
                js_api=None,
                width=1100,
                height=720,
                min_size=(840, 560),
                frameless=False,
            )
            if gui == "cocoa":
                configure_webkit_bridge(
                    window, lambda script: post_webkit_reply(window, url, script)
                )
            studies = ControlledStudyChat(
                api,
                (*mcp_command, "--mcp", "--mcp-capability", "write", "--workspace", str(workspace)),
            )

            def confirm_provider(title, message):
                try:
                    return (
                        bundled_page(window.get_current_url(), url)
                        and window.create_confirmation_dialog(title, message)
                        and bundled_page(window.get_current_url(), url)
                    )
                except Exception:
                    return False

            providers = ProviderChat(api, confirm_provider)
            try:
                expose_bridge(window, url, api, studies, providers)
                webview.start(gui=gui, http_server=False, private_mode=True)
            finally:
                providers.close()
    except Exception:
        if args.check or args.mcp:
            raise
        return _startup_error(
            args, "desktop_start_failed", "HARNS could not start its desktop window."
        )
    finally:
        api._close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
