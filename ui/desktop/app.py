"""Native HARNS host for the bundled local research interface."""

from __future__ import annotations

import argparse
import json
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


# Publish only the bundled frontend's desktop bridge contract.
_BRIDGE_METHODS = (
    "add_research_holding",
    "cancel_chat_stream",
    "cancel_study_operation",
    "capture_prices",
    "chat",
    "close_study_run",
    "commit_study_evidence",
    "create_chat_conversation",
    "execute_study_operation",
    "get_asset_catalog",
    "get_asset_history",
    "get_asset_sources",
    "get_chat_conversation",
    "get_chat_model_preference",
    "get_chat_status",
    "get_client_config",
    "get_disclosure_catalog",
    "get_local_model_settings",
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
    "install_local_model",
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
    "start_local_model",
    "start_study_interpretation",
    "start_technical",
    "start_weekday",
    "value_research_holding",
    "verify_disclosure_input",
)
_REMOTE_METHODS = ("get_remote_study_options", "run_remote_study", "run_remote_chat")


def expose_bridge(window, entry_url, api, studies):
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
    )


def main(argv: list[str] | None = None) -> int:
    from mcp_server import MCP_CAPABILITIES, run_server, tool_names

    parser = argparse.ArgumentParser(description="HARNS local desktop research")
    parser.add_argument("--workspace", type=Path, help="Trusted local workspace override")
    parser.add_argument(
        "--study-adapter",
        type=Path,
        help="Select an explicit pinned course adapter for study interpretations",
    )
    parser.add_argument(
        "--study-runtime", type=Path, help="Local Windows x64 study runtime directory"
    )
    parser.add_argument("--check", action="store_true", help="Check startup without a window")
    parser.add_argument("--mcp", action="store_true", help="Serve HARNS tools over MCP stdio")
    parser.add_argument(
        "--mcp-capability",
        choices=MCP_CAPABILITIES,
        action="append",
        default=[],
        help="Grant a capability to this MCP process. Repeat for each required capability.",
    )
    parser.add_argument(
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
        print("HARNS bundled UI is missing. Build the UI before launching.", file=sys.stderr)
        return 1

    workspace = workspace_path(args.workspace)
    from remote_study_chat import remote_worker

    from harns.application.local_runtime import default_local_adapter
    from harns.interfaces.desktop_api import DesktopAPI

    authenticate = None
    if sys.platform == "darwin" and not args.check and not args.mcp:
        from review_auth import authenticate_review

        authenticate = authenticate_review
    mcp_command = (
        (sys.executable,)
        if getattr(sys, "frozen", False)
        else (sys.executable, str(Path(__file__).resolve()))
    )
    try:
        remote = None if args.mcp or args.check else remote_worker(workspace)
    except (OSError, ValueError):
        print("HARNS remote study is unavailable. Check the workspace settings.", file=sys.stderr)
        remote = None
    adapter = args.study_adapter.resolve() if args.study_adapter else None
    if (
        sys.platform == "darwin"
        and adapter is None
        and args.study_runtime is None
        and remote is None
    ):
        adapter = default_local_adapter()
    api = DesktopAPI(
        workspace,
        mcp_command=(*mcp_command, "--mcp", "--workspace", str(workspace)),
        mcp_tools=tool_names(),
        remote_study_model=remote,
        allow_environment_remote=False,
        authenticate_review=authenticate,
        study_adapter=adapter,
        study_runtime=args.study_runtime.resolve() if args.study_runtime else None,
    )
    if args.mcp:
        run_server(api, frozenset(args.mcp_capability))
        return 0
    if args.check:
        status = api.get_workspace()
        print(json.dumps({"assets": str(assets), "workspace": str(workspace), **status}))
        return 0 if status.get("ok") is True else 1

    import atexit

    import webview
    from remote_study_chat import RemoteStudyChat

    atexit.register(api._local_model.stop)
    try:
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
            studies = RemoteStudyChat(
                api,
                (*mcp_command, "--mcp", "--mcp-capability", "write", "--workspace", str(workspace)),
            )
            expose_bridge(window, url, api, studies)
            webview.start(http_server=False, private_mode=True)
    finally:
        api._chat_sessions.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
