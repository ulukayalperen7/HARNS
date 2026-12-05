"""Native HARNS host for the bundled local research interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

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


def main(argv: list[str] | None = None) -> int:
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
        "--review-course", metavar="STUDY_ID", help="Review a completed course comparison locally"
    )
    args = parser.parse_args(argv)
    if args.review_course:
        from course_review import review_course

        return review_course(workspace_path(args.workspace), args.review_course)

    assets = asset_path()
    if not args.mcp and not assets.is_file():
        print("HARNS bundled UI is missing. Build the UI before launching.", file=sys.stderr)
        return 1

    workspace = workspace_path(args.workspace)
    from mcp_server import run_server, tool_names

    from harns.application.local_runtime import default_local_adapter
    from harns.application.remote_model_runtime import remote_model_enabled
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
    adapter = args.study_adapter.resolve() if args.study_adapter else None
    if (
        sys.platform == "darwin"
        and adapter is None
        and args.study_runtime is None
        and not remote_model_enabled()
    ):
        adapter = default_local_adapter()
    api = DesktopAPI(
        workspace,
        mcp_command=(*mcp_command, "--mcp", "--workspace", str(workspace)),
        mcp_tools=tool_names(),
        authenticate_review=authenticate,
        study_adapter=adapter,
        study_runtime=args.study_runtime.resolve() if args.study_runtime else None,
    )
    if args.mcp:
        run_server(api)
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
                js_api=api,
                width=1100,
                height=720,
                min_size=(840, 560),
                frameless=False,
            )
            studies = RemoteStudyChat(api, (*mcp_command, "--mcp", "--workspace", str(workspace)))
            window.expose(
                studies.get_remote_study_options, studies.run_remote_study, studies.run_remote_chat
            )
            webview.start(http_server=False, private_mode=True)
    finally:
        api._chat_sessions.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
