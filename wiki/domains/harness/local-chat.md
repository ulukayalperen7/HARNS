# Local model conversation

Chat connects to an independently running Ollama server on the fixed loopback
address `127.0.0.1:11434`. Start Ollama with a model you have chosen and
select **Connect** in Chat. HARNS does not install, download or start models.
The API accepts no caller-selected network endpoint, credential, executable or
filesystem path. Model selection is restricted to the server's advertised IDs.

Model text does not approve
evidence, certify numbers or complete human review. Read tools provide a bounded workspace
preview, saved-run inspection and an actual capability catalog. A user-configured study
scope enables exactly one corresponding weekday or technical action for that message.
Financial checks and mandatory stage ordering remain in the application recipes, shared
with the native research forms. Prompt restrictions do not certify generated numerical
claims or financial-advice compliance.

The provider request accepts at most 24 user/assistant messages and 64 KiB of text.
Generation is bounded to 512 output tokens, three model turns and four tool calls.
Provider responses are bounded to 2 MiB. Invalid calls, unsupported roles, redirects,
unadvertised models and malformed responses fail explicitly. Source inspection includes
the original parameters, caveats and a bounded preview of retained summaries; omitted
rows are not inferred.

## Historical research in Chat

Select a retained price snapshot in Chat before asking for a market-window
measurement. The model selects the tool and supplies the request. A response
without a tool call creates no calculation. Selected snapshot IDs are checked
before dispatch. An explicitly configured Analysis window bounds the
allowed dates and enables descriptive data only when the user consents. Without
that consent, historical source eligibility remains required.

The market-window tool returns scheduled OHLCV, complete-window returns and
closing drawdown, or configurable RSI crossings with optional intraday
Bollinger band touches and forward closes. Missing sessions stay visible.
Reproduce the calculation with its receipt through the CLI or MCP. The
model's chat text remains unverified. [MCP and replay](mcp-tools.md#market-window-measurements)

When a study provider is integrated, the controlled path uses a registered research scope
in the main composer to run the controlled MCP and evidence-verification path.
The selected scope supplies the grants, date cutoff and mode. Controlled
conversation is a separate selection and does not run financial calculations.
The registered scope and current question are used for controlled study requests.
The local streaming path remains available from the same composer.

## Optional OpenAI and Anthropic evidence assistance

In **Settings → AI providers**, enter the API model ID and key for a model that
supports structured output. The model ID and reported token counts are local
workspace settings. The API key is held in Windows Credential Manager or macOS
Keychain under the current user's workspace path. Moving or copying a workspace
requires configuring its key again. Removing a key leaves the usage totals.

Open a saved weekday or technical-event report, choose **Discuss**, then select
the provider in the Assistant. The native confirmation covers this send only.
The provider receives the question, metadata from the selected verified reports,
and the first page of up to 12 measurement rows from at most one selected report.
HARNS maps the requested report number to a pinned local identity and verifies
the requested measurement page and digest using the same read handlers as MCP.
The provider can select up to three rows. HARNS renders their exact recorded
values and links the report. No provider can start or approve a study, dispatch a
write, or submit its own numerical claims. Previous turns, raw datasets, and
unselected sources are excluded from cloud requests.

A send makes at most two requests with a shared network deadline and 512 output
tokens per request. Stop interrupts the active request. Cancelling the dialog
sends nothing. Stopping an admitted request does not reverse provider-side
processing or billing. HARNS does not automatically retry or switch providers.
Usage records reflect token counts reported with responses and can differ from
provider billing. Calculations and report replay remain available offline.

Live OpenAI and Anthropic acceptance and interactive macOS Keychain acceptance
remain pending. The automated suite uses simulated provider responses. A live
acceptance run requires the owner's explicit approval for billable requests.

Provider contracts: [OpenAI Responses](https://developers.openai.com/api/reference/resources/responses/methods/create)
and [Anthropic Messages with structured output](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).

## Saved conversations

The desktop saves conversations in the local workspace SQLite database. Chat restores
the selected conversation and its draft source selection. You can start a separate
conversation, reopen a saved one and rename it. Chat remembers the chosen Ollama model
for the workspace and selects it when the server advertises it. Saved turns contain the submitted
prompt, selected evidence IDs, runtime and model identity, status and verified run references.
Only successful generations save answer text and enter subsequent Ollama history. The
store supplies up to 11 completed pairs from that conversation within a 44 KiB
prompt/history budget. The current prompt and each answer are limited to 16 KiB.

Stopped, failed and interrupted prompts retain their status and linked study operations.
Partial answers and temporary runtime/tool messages stay in memory. The transcript
contains user-entered text in plaintext on the local device. Conversation methods accept no
credentials, and the store does not copy provider credentials or runtime logs.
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

For operator-scoped research, the composer ties the parent receipt to the saved
turn's prompt and requires a verified `INVESTIGATE` / `human_review_pending` outcome
with the same scope digest, `as_of` cutoff, authorized grants, executed study run IDs
and snapshot bindings. It replays the entire verified answer from committed evidence
before sending it as follow-up context. The routing size limit applies to the whole
request, including parent evidence and caveats. An oversized request withholds routing.
Parent context conveys no additional tool authority.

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
