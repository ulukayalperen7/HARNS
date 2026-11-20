# Local model conversation

The desktop Chat view connects to a local OpenAI-compatible MLX server on
`127.0.0.1:18080` or Ollama on `127.0.0.1:11434`. These are fixed loopback destinations;
the API accepts no cloud URL, API key, caller-selected executable or filesystem path.
Model selection is restricted to models advertised by the selected local server.

Conversation is separate from verified financial research. Model text does not approve
evidence, certify numbers or complete human review. The model can request two read-only
operations: a bounded workspace preview and inspection of an existing research run.
The backend dispatches only those operations and preserves actual run references.
Financial writes and calculations remain in the explicit research screens or the
registered external MCP tool adapter. Prompt restrictions are not a claim that every
model response has passed numerical or financial-advice verification.

Requests accept only user/assistant history, at most24 messages and64KiB of text.
Generation is bounded to512 output tokens, three model turns and four read-only calls.
Provider responses are bounded2MiB. Invalid calls, unsupported roles, redirects,
unadvertised models and malformed responses fail explicitly. Source inspection includes
the original parameters, caveats and a bounded preview of retained summaries; omitted
rows are not inferred. Chat history stays in the running client and is not an immutable
approved research record.

## Selected evidence and study handoff

Sources and History provide Discuss actions. The conversation accepts at most four
selected snapshot/run references through optional `context.snapshot_ids` and
`context.run_ids`. Each submission copies the IDs and history before background work.
Changing or clearing chips affects the next submission, not the active/completed turn.

Python resolves exact repository identities, independently of catalog preview limits.
Pinned source artifacts are size-bounded and integrity-checked. Missing or corrupt
records remain explicit unresolved entries; rejected snapshots expose diagnostics and
cannot originate a study. The resolved data is a labeled untrusted user-data message,
limited to16KiB within the existing64KiB conversation budget. It grants no authority.
Selected runs include metadata and total summary counts, without measurement rows;
the read-only inspection tool supplies its explicitly bounded measurement preview.

Backend-returned run references provide local Open report actions through verified
inspection. Model-authored Markdown does not create trusted application navigation.
Actual read-only tool receipts are expandable and bounded. Generated explanations
remain unverified, including when their referenced calculation is reproducible.

Accepted snapshot chips open the existing weekday/technical forms. The split and
descriptive mode require explicit input. Python revalidates source admission and
date bounds. Saved-result cards retain the originating conversation/turn, actual run,
submitted source/configuration and assessment; Discuss result selects that saved run
for a follow-up. Blocked calculations stay visibly blocked. Unchanged-request retries
use the same registered server attempt. Restart recovery and
explicit saved-operation reconciliation are available in History through
[durable study operations](STUDY_OPERATIONS.md). Model-triggered financial writes and
conversation persistence remain separate work under the [product checklist](PRODUCT_TODO.md).

## Streaming and Stop

The local runtime returns OpenAI-compatible Server-Sent Events (SSE). Text arrives
incrementally; fragmented tool arguments are assembled and validated before dispatch.
A terminal finish reason and SSE completion marker are required. Malformed, oversized,
truncated or disconnected responses are errors, not completed replies. Thinking fields
are not displayed. The synchronous Python chat method remains available.

The native client uses `start_chat_stream`, `read_chat_stream` and `cancel_chat_stream`
with a nonzero generation UUID. It drains events through the existing native bridge at
100 ms intervals; the browser is not given an additional HTTP chat endpoint. There is
one active stream, with a128-event/4MiB in-memory queue and coalesced text chunks. A stale
ID cannot read or stop another stream. Stop interrupts the active upstream socket;
cancellation wins over late completion. A100ms raw-read cancellation check keeps Stop responsive when the operating system does not wake a blocked reader on socket shutdown, while preserving the3/90s idle limits. Closing the native window cancels its stream.

Only completed prompt/reply pairs enter subsequent model history. Failed/cancelled
partial replies stay visibly interrupted and are excluded. Stream events are transient,
not persisted research or a resumable conversation log. External MCP tools do not expose
these chat-session operations.

## Managed Apple Silicon runtime

The optional MLX environment is separate from the HARNS runtime under
`~/Library/Application Support/HARNS/runtime/.venv`. Weights reside under the sibling
`models/` directory, with a trusted `runtime/model.json` describing the installed model.
The desktop Start local model action launches only that installed interpreter and
model directory, on loopback port18080, with offline model resolution. It does not
download weights, execute model repository code or accept a command from a conversation.
No system launch service is installed. A process started by this app is stopped when
the application exits; an independently running server is left alone.

The selected local base-model setup uses `mlx-community/Qwen3.5-4B-4bit`, revision
`0e7ffd5c629ef7719d4cbc04069232580bfa9d9c`, with MLX-LM0.32.2. Upstream
`Qwen/Qwen3.5-4B` revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` supplies the
Apache-2.0 license evidence. This is a base model for local application work, not a
group-fine-tuned course model or a measured improvement over a baseline. MLX request
template settings disable thinking to keep the bounded response budget usable.

Model weights and runtime logs are private generated artifacts outside Git and the
desktop download. See the official [MLX-LM project](https://github.com/ml-explore/mlx-lm)
and [model repository](https://huggingface.co/mlx-community/Qwen3.5-4B-4bit) for runtime
and model details. Model adaptation/evaluation remains governed by
[model training](MODEL_TRAINING_AND_EVALUATION.md).
