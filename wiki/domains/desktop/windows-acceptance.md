# Windows x64 desktop acceptance

HARNS uses pywebview and WebView2. The Windows package includes the native
host, React assets and Python core. No model runtime or model files are needed
to open a workspace, execute deterministic research or replay saved evidence.

## Build on Windows

Use a Windows x64 build machine with Node/npm, uv 0.13.8 and CPython 3.13.18.
Provision the Microsoft Visual C++ runtime and WebView2 on the target before the
offline run. Microsoft supplies a standalone Evergreen installer for offline
distribution. [Microsoft WebView2 distribution](https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution)

From the checkout in PowerShell:

```powershell
uv venv --python 3.13.18 ui/desktop/.venv
$desktop = ".\ui\desktop\.venv\Scripts\python.exe"
uv pip install --python $desktop -r ui/desktop/requirements-windows.lock -e .
npm --prefix ui ci
npm --prefix ui run build
$sourceCheck = Join-Path $env:TEMP ("harns-source-check-" + [guid]::NewGuid())
& $desktop ui/desktop/app.py --check --workspace $sourceCheck
if ($LASTEXITCODE -ne 0) { throw "Source startup failed" }
& $desktop -m unittest discover -s ui/desktop -p "test_m*.py"
if ($LASTEXITCODE -ne 0) { throw "MCP checks failed" }
& $desktop ui/desktop/build.py
$exe = ".\ui\desktop\dist\HARNS\HARNS.exe"
$clean = Join-Path $env:TEMP ("harns-check-" + [guid]::NewGuid())
$check = & $exe --check --workspace $clean
if ($LASTEXITCODE -ne 0 -or -not ($check | ConvertFrom-Json).ok) { throw "Packaged startup failed" }
Get-FileHash $exe -Algorithm SHA256
```

Transfer the entire `ui/desktop/dist/HARNS` directory to the clean Windows
machine. The packaged executable keeps standard streams for startup checks and
MCP. The bootloader hides the console when the GUI owns it. Record the file hash
and the Windows build that produced it. [PyInstaller Windows console options](https://pyinstaller.org/en/stable/usage.html#windows-and-macos-specific-options)

To launch from source, set `$workspace` to the local workspace path and run
`& $desktop ui/desktop/app.py --workspace $workspace`.

## Offline acceptance

Use a clean Windows x64 machine with WebView2 available. Run the extracted
app with a fresh workspace, open a restored copy of an existing workspace,
and verify that a deterministic study, retained evidence and conversation
history work with external networking disabled. Try a new interpretation
to check the unavailable state. Keep the original SQLite and artifact
directory intact. Record the package revision, WebView2 version, startup result
and the receipts used for replay.

Use the [release checklist](release-verification.md#release-gates) to distinguish
the headless packaged smoke test, interactive WebView2 and a clean-machine run.
