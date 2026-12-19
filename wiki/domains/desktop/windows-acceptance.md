# Windows x64 desktop acceptance

The controlled study worker accepts the tokenizer's Qwen assistant-end token
and the model's configured EOS. Only a terminal stop token yields a complete
generation. HARNS still parses and verifies the response. Earlier Windows
worker identities remain registered for replay of retained interpretations.

The Windows application uses pywebview and WebView2. Study interpretations can run on
the CPU with the upstream Qwen model and the original Kaggle PEFT adapter. Chat model
management and device-owner review authentication have separate platform contracts.
The package and study runtime have separate Windows x64 dependency locks. The
[release gates](release-verification.md#release-gates) tracks clean-host offline acceptance.

Provision a fresh study environment when the lock changes. The worker records the
new PyTorch and Transformers versions and accepts the previous saved profiles for
replay. Existing adapters and model files can be reused after digest verification.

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

## Prepare the local study runtime

Install the interpreter and virtual environment **on the target machine**, at
its final location. Use connected provisioning or an operator-staged offline
wheelhouse. Example connected preparation:

```powershell
$runtime = Join-Path $env:LOCALAPPDATA "HARNS-study-runtime"
uv venv --python 3.13.18 "$runtime\venv"
$python = "$runtime\venv\Scripts\python.exe"
uv pip install --python $python -r ui/desktop/requirements-windows-study.lock
& $python -c "from huggingface_hub import snapshot_download; import sys; snapshot_download('Qwen/Qwen3.5-4B', revision='851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a', local_dir=sys.argv[1], allow_patterns=['LICENSE','chat_template.jinja','config.json','merges.txt','*.safetensors','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','vocab.json'])" "$runtime\model"
```

Copy the two files from the privately retained `kaggle-result/adapter` into a local
adapter directory: `adapter_model.safetensors` and `adapter_config.json`.
On the first generation, HARNS copies and verifies 9,342,815,919 bytes of pinned
base model files in a private temporary directory. The worker loads only these
verified copies and keeps the model and tokenizer in memory for subsequent
generations. Each desktop instance runs at most one study generation at a time.
Allow disk space for one verified copy per active instance and enough RAM for
the FP32 model while the desktop is open.

Changes to the selected files or runtime configuration retire the worker. A
timeout, cancellation, or worker failure also retires it. The next generation
verifies and stages the files again before loading. Closing the desktop stops the
worker and removes its verified copy. Windows owns process-tree termination if
the desktop exits abruptly. A forced desktop termination can leave its
temporary directory on disk.

[Qwen base revision](https://huggingface.co/Qwen/Qwen3.5-4B/tree/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a)
and [training artifact identity](../harness/model-training-and-evaluation.md#measured-pilot).

The application bundle contains the desktop launcher, UI assets and Python application.
Provision the study environment and weights separately. For an offline wheelhouse,
create the same target venv and install its pinned lock with
`uv pip install --python $python --no-index --find-links $wheelhouse -r ui/desktop/requirements-windows-study.lock`.
The worker validates both adapter files (1,015 bytes for the configuration and
3,674,248 bytes for the weights) and the nine base files in its pinned manifest.
Verify available memory and disk on the target computer before offline acceptance.

[Pinned files and hashes](../../../src/harns/application/windows_study_runtime.py)

## Offline run

Use separate restored copies of the same acceptance workspace for forms, base and
adapter. Disconnect external networking after provisioning and retain loopback for
the native assets server. Run the five registered study questions with each
selection. Start each invocation after closing the preceding application.

```powershell
& $exe --workspace $formsWorkspace
& $exe --workspace $baseWorkspace --study-runtime $runtime
& $exe --workspace $adapterWorkspace --study-runtime $runtime --study-adapter $adapterDirectory
```

A selected study profile uses an isolated child interpreter, verified local
safetensors, offline Transformers settings, and a fixed greedy CPU generator.
The harness verifies model measurements, labels and required caveats. A rejected
interpretation is a measured outcome. Record all question IDs, selected evidence,
cutoffs, missing horizons, assessments and screen results alongside OS build, CPU,
RAM, elapsed times, executable hash, selected model and adapter identities. A
successful `--check` covers package startup only. Clean-machine GUI rendering,
all five offline questions, retained-result replay and backup restoration each
require their own observed result.
