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
the native window loads. Startup performs no reverse DNS lookup. The static
server disables caching and directory listings, stays within the bundled asset
directory, and stops when the window loop exits. The launcher then closes the
desktop's chat and local inference resources, including after a window startup
failure.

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

## Study interpretation model

On supported Apple Silicon systems the launcher uses the
[installed blended adapter](../harness/runtime.md#study-model-selection) by
default when provisioned. To select the pinned reference adapter for new study interpretations,
launch:

```sh
ui/desktop/.venv/bin/python ui/desktop/app.py --workspace PRIVATE_WORKSPACE \
  --study-adapter PRIVATE_MLX_ADAPTER_DIRECTORY
```

Supply the converted directory produced by the [Kaggle adapter probe](../harness/model-training-and-evaluation.md#measured-pilot).
HARNS verifies the configuration and safetensors digests before staging a private
copy. Missing or substituted weights produce a runtime failure. Each attempt
records its model, revision, worker digest and, when selected, adapter identity.
Base and adapted receipts replay from either profile. The model worker runs with
network access denied. This option controls study interpretation in History.

For a remote GPU study model, set the [model environment](../harness/runtime.md#study-model-selection)
before launching and omit local model path arguments.

## Remote inference and native UI boundary

The desktop reads public remote-study settings from the selected workspace's
remote-study.json. Add allow_outbound set to true and keep the existing model
identity and HTTPS endpoint fields there. Supply HARNS_MODEL_API_KEY through the
process environment from your operating system's credential store or an approved
secret manager. Set HARNS_MODEL_BASE_URL in the same process to the exact endpoint
authorized to receive the token. Move any token in an older JSON file into the
secret store before using the new desktop version. Each workspace must opt in.
For an environment-only desktop launch, set the same model settings in the process
environment and set `HARNS_REMOTE_STUDY_WORKSPACE` to the exact absolute path of
the workspace whose data can be sent. Operator-invoked CLI research still supports
its explicit environment configuration.

The desktop bridge exposes the bundled frontend's declared methods and checks the
current entry URL before dispatch. The loopback assets server validates the Host
header, blocks files outside the bundle, and sends a content security policy.
Model links open through the external browser and retained reports remain sandboxed.

## macOS distribution

The macOS arm64 package is `ui/desktop/dist/HARNS-macos-arm64.dmg`. Open the image
and drag `HARNS.app` onto its `Applications` shortcut. The image contains the app
bundle and that shortcut, with no user workspace or test research included.

The build runs `hdiutil verify` to check the image. Run the mounted app with
`--check` against a distinct empty workspace with `PYTHONPATH` and `VIRTUAL_ENV`
unset to verify local bundle startup.

The build bundles the UI, HARNS package data/metadata and webview resources. It
does not package a model, provider credentials or an existing user workspace.
Actual provider access still needs a network connection and can fail explicitly.
Developer signing, notarization and automatic updates remain separate release steps.
Verify each generated bundle independently. Windows x64 has a separate
[build and offline acceptance procedure](windows-acceptance.md).
