# Local model conversation

The MLX and Ollama providers in Chat connect to a local OpenAI-compatible MLX server on
`127.0.0.1:18080` or Ollama on `127.0.0.1:11434`. These are fixed loopback destinations;
the API accepts no cloud URL, API key, caller-selected executable or filesystem path.
Model selection is restricted to models advertised by the selected local server.

Conversation is separate from verified financial research. Model text does not approve
evidence, certify numbers or complete human review. Read tools provide a bounded workspace
preview, saved-run inspection and an actual capability catalog. A user-configured study
scope enables exactly one corresponding weekday or technical action for that message.
Financial checks and mandatory stage ordering remain in the application recipes, shared
with the native research forms. Prompt restrictions do not certify generated numerical
claims or financial-advice compliance.

The provider request accepts at most 24 user/assistant messages and 64 KiB of text.
Generation is bounded to512 output tokens, three model turns and four tool calls.
Provider responses are bounded2MiB. Invalid calls, unsupported roles, redirects,
unadvertised models and malformed responses fail explicitly. Source inspection includes
the original parameters, caveats and a bounded preview of retained summaries; omitted
rows are not inferred.

## Verified research

Choose **Verified studies** to send a question to the configured study model.
On Apple Silicon with the blended adapter installed, the chat uses managed MLX
and hides model selection. The **Verified studies** button opens the scope and
cutoff controls in the same conversation using the same weights. The study model receives up to three
recent completed study exchanges from this conversation, including the measurements
behind a verified weekday result. A conversational reply has no verification receipt.
Select the study and cutoff and submit a question to request new measurements.
The desktop binds the exact question to
the selected grants. The model proposes an action, the local controller authorizes
it, MCP executes it and the verifier checks the interpretation. Reopen the
conversation to see the result, its source limitations and routing receipt. Weekday
results compare pattern counts, gross returns, assumed costs and unconditional
returns across discovery and holdout. The display reads the saved evidence bundle.
For a brief explanation of that result, the study model selects the focus and the
launcher renders the corresponding retained figures in Turkish or English.
A rejected interpretation remains visible as an unsuccessful study.

The native launcher reads `remote-study.json` in the default HARNS application
support directory. Its six string keys are `HARNS_MODEL_BASE_URL`,
`HARNS_MODEL_API_KEY`, `HARNS_MODEL_NAME`, `HARNS_MODEL_RUNTIME`,
`HARNS_MODEL_ADAPTER_SHA256` and `HARNS_MODEL_ADAPTER_CONFIG_SHA256`.
The private `study-scopes.json` in the active workspace holds an array of
`{label, scope, grants}` entries. Each scope uses the production event-study,
macro-context or refusal contract without a question binding. Each grant selects
a permitted study action for that scope. The launcher accepts owner-only regular
files on macOS. Credentials stay in the native process. The browser receives the
model alias, scope labels, cutoff dates and opaque selection IDs.

## Saved conversations

The desktop saves conversations in the local workspace SQLite database. Chat restores
the selected conversation and its draft source selection. You can start a separate
conversation, reopen a saved one and rename it. Chat remembers the chosen runtime and
model for the workspace and selects it when the server advertises it. Saved turns contain the submitted
prompt, selected evidence IDs, local model identity, status and verified run references.
Only successful generations save answer text and enter subsequent model history. The
store supplies up to 11 completed pairs from that conversation within a 44 KiB
prompt/history budget. The current prompt and each answer are limited to 16 KiB.

Stopped, failed and interrupted prompts retain their status and linked study operations.
Partial answers and temporary runtime/tool messages stay in memory. The transcript
contains user-entered text in plaintext on the local device. The bridge accepts no
authentication fields and the store does not copy provider credentials or runtime logs.
Conversation pages show at most 20 turns, with older pages accessible in Chat. They
reference canonical study operations and immutable reports in their own stores.

## Selected evidence and study handoff

Sources and History provide Discuss actions. The conversation accepts at most four
selected snapshot/run references through `context.snapshot_ids` and `context.run_ids`.
Each submission freezes the IDs and reads its conversation history before background
work. Changing or clearing chips updates the draft for the next turn.

Python resolves exact repository identities, independently of catalog preview limits.
Pinned source artifacts are size-bounded and integrity-checked. Missing or corrupt
records remain explicit unresolved entries; rejected snapshots expose diagnostics and
cannot originate a study. The resolved data is a labeled untrusted user-data message,
limited to16KiB within the existing64KiB conversation budget. It grants no authority.
Selected runs include metadata and total summary counts, without measurement rows;
the read-only inspection tool supplies its explicitly bounded measurement preview.

Select a saved run with Discuss before asking for exact measurements. The local model
can call `get_measurement_catalog` and then `get_measurement_summaries` in the two
available tool rounds. These tools return the same digest-bound rows used by the
Measurements table in History. They preserve retained numbers and source limitations.
Further pages can be requested in another turn.

Catch-up reports can be selected with Discuss and inspected through the read-only
run tool. Split reports include a bounded summary preview for each period and the
exact reference definition. Verify full tables in History.

Backend-returned run references provide local Open report actions through verified
inspection. Model-authored Markdown does not create trusted application navigation.
Actual tool receipts are expandable and bounded. Generated explanations
remain unverified, including when their referenced calculation is reproducible.

Accepted snapshot chips open the existing weekday/technical forms. The split and
descriptive mode require explicit input. Python revalidates source admission and
date bounds. Saved-result cards retain the originating conversation/turn, actual run,
submitted source/configuration and assessment; Discuss result selects that saved run
for a follow-up. Blocked calculations stay visibly blocked. Unchanged-request retries
use the same registered server attempt. Restart recovery and
explicit saved-operation reconciliation are available in History through
[durable study operations](study-operations.md). A reopened conversation resolves its
saved operation IDs through the same service.

## Configured conversational analysis

Analysis is off by default. Select one accepted snapshot, enable one study for the next
message and fill its start, out-of-sample split, research cutoff and explicit mode.
Weekday analysis requires a per-side cost in basis points, including zero when intended.
Technical analysis uses the Python-owned `technical-catalog:1` preset: the current
TechnicalEventConfig indicator/trend defaults,1/3/5/10-session horizons, volume ratio1.5,
minimum sample20 and persistence3. The expanded configuration is pinned in the operation.
Settings are copied per submitted turn and permission resets off after submission.
Missing settings fail visibly; the model cannot fill them with unacknowledged assumptions.

The optional native `study` request contains kind/source/start/split/as_of/descriptive
plus weekday cost or technical preset. Python assigns the conversation/turn correlation
UUIDs and checks
that its source is the single selected snapshot. `analyze_weekday` or `analyze_technical`
accepts only an empty object and executes that pinned scope. `get_capabilities` describes
actual callable tools, read/calculate scope and missing study prerequisites. A single
backend submission UUID deduplicates repeated action calls within a turn, regardless of
provider call IDs. User text, model arguments and tool evidence cannot supply execution
identities, change mode, alter presets or add lifecycle/review authority.

Prepared/completed/uncertain operations emit independent native receipts. Cards remain
visible when model prose fails or stops, with explicit Check status, Resume study and
lifecycle-ID Open report actions. History refreshes on entry and discovers durable
operations after restart. Strict quality blocks retain their blocked assessment;
descriptive results remain conditional. No model-generated text is a verified explanation.
The synchronous Python chat method can originate the same scoped action; if its final
answer fails, recover the durable record in History. Streaming additionally exposes its
independent receipts before final prose.

## Streaming and Stop

The local runtime returns OpenAI-compatible Server-Sent Events (SSE). Text arrives
incrementally; fragmented tool arguments are assembled and validated before dispatch.
A terminal finish reason and SSE completion marker are required. Malformed, oversized,
truncated or disconnected responses are errors, not completed replies. Thinking fields
are not displayed. The synchronous Python chat method remains available.

The native client calls `start_chat_stream` with a saved conversation ID and submitted
prompt/settings. Python assigns the turn and stream IDs. `read_chat_stream` and
`cancel_chat_stream` use that stream ID. The client drains events through the native bridge at
100 ms intervals; the browser is not given an additional HTTP chat endpoint. There is
one active stream, with a128-event/4MiB in-memory queue and coalesced text chunks. A stale
ID cannot read or stop another stream. Stop interrupts the active upstream socket;
cancellation wins over late completion. A100ms raw-read cancellation check keeps Stop responsive when the operating system does not wake a blocked reader on socket shutdown, while preserving the3/90s idle limits. Closing the native window cancels its stream.

A generation lock prevents a second host on the same workspace from claiming a live
turn. If the owning host exits before a terminal write, the workspace records the turn
as interrupted when it is reopened. Stream text does not resume. A bounded latest-operation
map survives text Stop, failure and event-queue overflow and is returned by stream reads.
Stop and the short durable dispatch signal share an atomic admission guard. Stop before
dispatch cancels prepared work; Stop after dispatch allows that financial handler to finish
or reconcile and prohibits subsequent action calls. Financial work runs outside the
cancellation lock. External MCP tools do not expose these chat-session operations.

## Managed Apple Silicon runtime

On Apple Silicon macOS 14 or later, Settings shows the installed model, revision,
size, loopback connection, startup state and whether its files are ready for offline
startup. Download and install requires explicit consent for the displayed transfer.
The installer checks fixed runtime and model artifact sizes and digests, stages the
files privately and publishes the verified profile under the HARNS support directory
at `runtime/mlx-<model-name>-<revision>/`. Interrupted setup can be retried in Settings.
A fresh setup transfers up to 5.27 GB and needs about 6.4 GB of free disk space.

The installer can reuse a downloaded snapshot in `models/<model-name>-<revision>/`.
It checks every pinned inference file's size and digest. With a matching MLX-LM
installation in `runtime/.venv` and a snapshot containing only the model files and
Hub metadata, setup updates `runtime/model.json` atomically without a download or
copy. Run from the repository root with HARNS and its local server stopped:

```sh
uv run --locked python -c 'from threading import Event; from harns.application.local_model_install import install_profile; from harns.application.local_runtime import model_directory; install_profile(model_directory() / "runtime", print, Event())'
```

Otherwise, setup can copy verified snapshot files into its staged profile and download
the missing runtime and license. If verification fails, the snapshot stays in place
and setup reports the offending file.

Start local model launches the fixed interpreter and model directory on loopback
port 18080 with offline model resolution. An app-owned model process stops when the
application exits. An independently running MLX or Ollama server remains independent.

The local base-model setup uses `mlx-community/Qwen3.5-4B-8bit`, revision
`1704583a86670ba531b7f2c92530a2f725cfd45b`, with MLX-LM 0.32.2. The model assets
including the license total 5,163,536,033 bytes on disk. Upstream
`Qwen/Qwen3.5-4B` revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` supplies the
Apache-2.0 license evidence. The course profile adds the pinned LoRA adapter. MLX request
template settings disable thinking to keep the bounded response budget usable. Validated
scope instructions share the single initial system message required by the Qwen template.

Model weights and runtime logs are private generated artifacts outside Git and the
desktop download. See the official [MLX-LM project](https://github.com/ml-explore/mlx-lm)
and [model repository](https://huggingface.co/mlx-community/Qwen3.5-4B-8bit/tree/1704583a86670ba531b7f2c92530a2f725cfd45b) for runtime
and model details. Model adaptation/evaluation remains governed by
[model training](model-training-and-evaluation.md).

### Empty-profile macOS installation check

On Apple Silicon, installation verifies the pinned runtime and model assets before
publishing the profile. An intact profile can be reused. The installer tests cover
verification and reuse. Fresh-machine setup is tracked at the release owner.
[Installer tests](../../../tests/test_local_model_install.py) · [Release gates](../../project/course/desktop-acceptance.md#release-gates)
