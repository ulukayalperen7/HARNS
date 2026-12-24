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
uv export --locked --only-dev --no-hashes | uv pip install --python $desktop -c - pytest
& $desktop -m pytest -q -o 'pythonpath=. ui/desktop' ui/desktop
if ($LASTEXITCODE -ne 0) { throw "Desktop checks failed" }
& $desktop ui/desktop/build.py
$exe = ".\ui\desktop\dist\HARNS\HARNS.exe"
& $desktop ui/desktop/check_package.py $exe
if ($LASTEXITCODE -ne 0) { throw "Package checks failed" }
Get-FileHash $exe -Algorithm SHA256
```

Transfer the entire `ui/desktop/dist/HARNS` directory to the clean Windows
machine. Python, Node, compilers, model weights, and historical research
directories are unnecessary on that machine. The packaged executable keeps
standard streams for startup checks and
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

Offline operation and network silence are separate checks. In connected startup
traces, WebView2 requested `config.edge.skype.com` with both the HARNS UI and a
blank loopback page. Microsoft lists this endpoint for Edge experimentation
and configuration. Record HARNS requests and WebView2 runtime requests
separately when checking egress. [Microsoft Edge endpoints](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-security-endpoints)

Use the [release checklist](release-verification.md#release-gates) to distinguish
the headless packaged smoke test, interactive WebView2 and a clean-machine run.

## Windows Hello review

Use Windows 11 with Windows Hello configured. Start HARNS as the signed-in
physical console user from a normal desktop session. In a restored acceptance
workspace, open a pending descriptive study with a verified interpretation in
**History**. Submit a review and cancel the Windows dialog. Verify History
contains no new review. Submit it again and complete Windows Hello in the
native dialog. Verify the review records the account SID. Close the study and
confirm that HARNS requests a fresh verification from the same account.
Reopen the workspace and verify the retained assessment and review.

HARNS checks that its window belongs to its own process and that the process
and shell belong to the same active console account and logon. It repeats
those checks after verification. Older Windows versions, remote sessions and
unavailable Windows Hello prevent review mutations. The Windows credential
broker owns the prompt. [Microsoft desktop consent verifier](https://learn.microsoft.com/en-us/windows/win32/api/userconsentverifierinterop/nf-userconsentverifierinterop-iuserconsentverifierinterop-requestverificationforwindowasync)
