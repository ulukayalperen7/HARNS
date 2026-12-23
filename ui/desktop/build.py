"""Bundle the installed HARNS core and the prebuilt local UI."""

import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main() -> int:
    desktop = Path(__file__).resolve().parent
    ui = desktop.parent / "dist"
    if not (ui / "index.html").is_file():
        raise SystemExit("Run npm --prefix ui run build from the repository root before packaging.")

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--onedir",
        "--name",
        "HARNS",
        "--distpath",
        str(desktop / "dist"),
        "--workpath",
        str(desktop / "build" / "work"),
        "--specpath",
        str(desktop / "build"),
        "--additional-hooks-dir",
        str(desktop / "hooks"),
        "--exclude-module",
        "pytest",
        "--add-data",
        f"{ui}:ui",
        "--collect-data",
        "harns",
        "--collect-data",
        "webview",
        "--recursive-copy-metadata",
        "harns",
        "--copy-metadata",
        "pywebview",
        "--recursive-copy-metadata",
        "mcp",
        "--hidden-import",
        "harns.interfaces.desktop_api",
    ]
    if sys.platform == "win32":
        # MCP and --check require standard streams when launched from another process.
        command.extend(("--console", "--hide-console", "hide-early"))
    else:
        command.append("--windowed")
    if sys.platform == "darwin":
        command.extend(
            (
                "--icon",
                str(desktop / "assets" / "HARNS.icns"),
                "--osx-bundle-identifier",
                "org.harns.desktop",
            )
        )
        for module in (
            "webview.platforms.cocoa",
            "objc",
            "AppKit",
            "Foundation",
            "WebKit",
            "LocalAuthentication",
        ):
            command.extend(("--hidden-import", module))
    command.append(str(desktop / "app.py"))
    result = subprocess.call(command, cwd=desktop)
    if result or sys.platform != "darwin":
        return result
    image = desktop / "dist" / f"HARNS-macos-{platform.machine()}.dmg"
    with tempfile.TemporaryDirectory(prefix="harns-package-") as staging:
        app = Path(staging) / "HARNS.app"
        shutil.copytree(desktop / "dist" / "HARNS.app", app, symlinks=True)
        (Path(staging) / "Applications").symlink_to("/Applications")
        result = subprocess.call(
            [
                "hdiutil",
                "create",
                "-volname",
                "HARNS",
                "-srcfolder",
                staging,
                "-ov",
                "-format",
                "UDZO",
                str(image),
            ]
        )
        if result:
            return result
    return subprocess.call(["hdiutil", "verify", str(image)])


if __name__ == "__main__":
    raise SystemExit(main())
