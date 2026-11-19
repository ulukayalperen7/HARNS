# Controlled sequential tool execution

Implement a bounded in-process controller, separate from the canonical ResearchRun lifecycle.
Trusted application composition supplies a fixed tuple of uniquely named, versioned steps,
each with pinned JSON-object parameters, and matching Python handlers. External source/model
text cannot create a step, register a handler, change parameters or grant permissions.

Only the next tool may execute. Reject unknown/out-of-order/changed-parameter requests before
handler invocation. Canonical JSON key order is immaterial. Successful matching retries reuse
the original receipt without calling the handler. Stop on blocked/inconclusive gates or a
technical failure, retaining completed receipts. Cancellation prevents additional calls.
Reject reentrant execution. No automatic retry or resumable/distributed execution is claimed.

Handlers consume pinned parameter bytes and immutable prior receipts. Their outcome contains
one retained artifact, pass/blocked/inconclusive, and a bounded reason code. The controller
verifies artifact reference, size, digest and bytes before accepting it. Handlers are trusted
application adapters: integrity is not financial truth, source approval or temporal eligibility.
Parameters are at most64KiB; tool outputs at most256KiB. Maximum32 steps. All names/version/
reason strings are trimmed bounded ASCII identifiers. A failing handler or malformed outcome
terminates FAILED with sanitized exception category; no private exception text is retained.

Wire one real fixed workflow: reproduce_context_selection -> check_context_admission.
Both handlers use exact read-only selection/source reproduction. Emit metadata/refs/counts,
never source text. Unknown instructor approval or historical eligibility blocks admission;
observed assumptions cannot upgrade it. Empty selection also blocks. No automatically approved
source list, committed evidence or Strategy E performance is invented.

Archive a deterministic transcript of the fixed plan, receipts and operational status.
Context transcript replay recomputes with read-only artifacts and compares the exact reference.
CLI audit-context accepts a bounded JSON artifact reference file and artifact directory,
returns0 only if admitted,1 if blocked/inconclusive,2 on failure, sanitized output only.
All current genuine source imports remain blocked. This is not a durable ResearchRun,
human approval workflow, full evidence commitment, general financial-tool catalogue or MCP server.
