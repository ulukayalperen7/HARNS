# Native HARNS desktop

This host loads the bundled React UI in a native pywebview window. Its only Python
bridge is `harns.interfaces.desktop_api.DesktopAPI`. Financial calculations and
stored research remain owned by the installed HARNS core.

## Develop and build

From the repository root, create a dedicated desktop environment and install the
core from the same checkout. Use the project-pinned version of uv from
[development setup](../../cross-cutting/development/local-development.md#local-development-commands).

```sh
uv venv --python 3.13.18 ui/desktop/.venv
uv pip install --python ui/desktop/.venv --requirements ui/desktop/requirements-macos.lock -e .
npm --prefix ui ci
npm --prefix ui run build
ui/desktop/.venv/bin/python ui/desktop/app.py
```

The requirements lock is for macOS. The unpinned host requirements are in
`ui/desktop/requirements.txt`.

The default workspace is `~/Library/Application Support/HARNS` on macOS. SQLite
research and content-addressed artifacts stay in that workspace. The webview
uses a nonpersistent session to load the bundled UI without a retained browser cache.
`--workspace /absolute/local/path` selects a trusted test workspace.

Bundled assets are served on an ephemeral `127.0.0.1` port that is listening before
the native window loads. Startup performs no reverse DNS lookup. Windows requires
WebView2 and macOS requires WKWebView. A missing renderer prevents the app from
opening the window and displays a startup error. The static
server disables caching and directory listings, stays within the bundled asset
directory, and stops when the window loop exits.

Verify initialization without opening a window. The routing tests reuse core
fixtures that import pytest, so install its locked development version before discovery.

```sh
ui/desktop/.venv/bin/python ui/desktop/app.py --check --workspace /tmp/harns-desktop-check
uv export --locked --only-dev --no-hashes | uv pip install --python ui/desktop/.venv -c - pytest
ui/desktop/.venv/bin/python -m unittest discover -s ui/desktop -p 'test_*.py'
```

`--check` requires the built UI and installed core, initializes the workspace, and
prints the API's actual workspace/runtime envelope. It does not acquire prices,
run financial analysis or connect a model.

Package with the same interpreter that has the HARNS core and native dependencies:

```sh
ui/desktop/.venv/bin/python ui/desktop/build.py
```

On macOS the build also creates and verifies `HARNS-macos-arm64.dmg` (or the matching
architecture suffix) with the app and Applications shortcut.

PyInstaller outputs go only under `ui/desktop/dist` and `ui/desktop/build`. A repeated
build replaces the generated HARNS output there. On macOS the native bundle is
`ui/desktop/dist/HARNS.app`. A packaged startup check can be run directly:

```sh
ui/desktop/dist/HARNS.app/Contents/MacOS/HARNS --check --workspace /tmp/harns-bundle-check
```

## Model availability and the native UI boundary

The launcher starts the bundled UI with no installed model. Use the research
forms, CLI or MCP for deterministic work. Chat probes an independently running
Ollama server when you select **Connect**. Historical interpretations remain
readable in History without a server.

The desktop bridge exposes the bundled frontend's declared methods and checks the
current entry URL before dispatch. The loopback assets server validates the Host
header, blocks files outside the bundle, and sends a content security policy.
On WKWebView, HARNS delivers pywebview bridge replies to the bundled page through
the native JavaScript API without `eval`.
Model links open through the external browser and retained reports remain sandboxed.

## macOS distribution

The macOS arm64 package is `ui/desktop/dist/HARNS-macos-arm64.dmg`. Open the image
and drag `HARNS.app` onto its `Applications` shortcut. The image contains the app
bundle and that shortcut, with no user workspace or test research included.

The build runs `hdiutil verify` to check the image. On a Mac, run the following
from the checkout after the build. The package check starts the executable
with a minimal environment and an isolated workspace. It verifies MCP stdio,
default read-only authority, a deterministic result and replay after restart.

```sh
mount="$(mktemp -d)"
workspace="$(mktemp -d)"
image="ui/desktop/dist/HARNS-macos-$(uname -m).dmg"
hdiutil attach -readonly -nobrowse -mountpoint "$mount" "$image"
exe="$mount/HARNS.app/Contents/MacOS/HARNS"
ui/desktop/.venv/bin/python ui/desktop/check_native_window.py
ui/desktop/.venv/bin/python ui/desktop/check_package.py "$exe"
wc -c "$image"
# Disable external network connectivity before the interactive run.
"$exe" --workspace "$workspace"
```

In the fresh workspace, verify that the window opens and closes with Wi-Fi and
other external interfaces disconnected. To verify retained evidence and device
authentication, restore a test copy of a workspace with a pending descriptive
study and a verified interpretation. Launch the same executable with
`"$exe" --workspace "$restored"`, substituting the restored copy for
`$restored`. In **History**, open the study and submit a review. Cancel the
first device-owner prompt and check that the review list and lifecycle are
unchanged. Submit again and authenticate as the active local account. Confirm
that the expected macOS account and UID appear on the retained review.
Close the study through a fresh prompt from that account, then reopen the app
and verify the review, lifecycle, and source-linked report. Keep the original
workspace and artifacts intact. Close HARNS and run `hdiutil detach "$mount"`
after the checks.

The build bundles the UI, HARNS package data/metadata and webview resources. It
does not package a model, provider credentials or an existing user workspace.
Actual provider access still needs a network connection and can fail explicitly.
Developer signing, notarization and automatic updates remain separate release steps.
Verify each generated bundle independently. Windows x64 has a separate
[build and offline acceptance procedure](windows-acceptance.md).
