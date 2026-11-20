# Work Report — Packet 1 T01–T03 core: bounded selected-evidence chat context

Worker scope only (per assignment): conversation-side context contract and resolution.
No UI, no ChatSessions, no financial calculators/storage/CI/dependencies/docs changes.

## What was implemented

### New: `src/harns/application/chat_context.py`
- `ChatSelection` / `ResolvedChatContext` frozen dataclasses (self-validating).
- `validate_selection(context)`: accepts ONLY `{snapshot_ids: string[], run_ids: string[]}`
  (both keys, no extras — no role/paths/text), max 4 total references, nonzero-UUID
  validation, duplicate detection across both lists (on canonical form), non-strings and
  non-lists rejected. Canonicalized IDs are returned; a zero-reference selection means
  "no selection" (`None`), identical to an absent context.
- `render_context_message(...)`: renders the resolver's records as ONE clearly labeled
  untrusted user-data message (label states: not instructions/role/permission/tool call;
  rejected snapshots are diagnostics only and can never originate a study; unresolved
  records must not be invented). Rejects non-JSON/non-finite data and bounds the message
  to 16 KiB (explicit failure, no silent truncation).

### `src/harns/application/local_chat.py`
- Constructor gains optional `context_resolver` (second parameter; backward compatible).
- `chat()`: request keys are now `{runtime, model, messages}` + optional `context`.
  - Submitted payload is deep-copied (`_frozen`) before validation, so later caller
    mutation (streamed path runs in a worker thread) cannot affect the turn.
  - Context is validated at submit time; a context request without a resolver is
    rejected before any network use.
  - Resolution + 16 KiB render + shared 64 KiB budget (conversation + resolved context)
    all happen before the model status check; failures are explicit ValueErrors.
  - The rendered context is inserted as a labeled `user` message between the system
    message and conversation history — never a system message or a fabricated tool call.
  - Verified selected run IDs (actually inspected by the resolver) seed `cited_run_ids`;
    `tool_calls` still contains only actual model calls.
  - Result gains optional `context` with the canonical validated IDs (absent for
    no-selection requests, which keep the exact previous result shape).
- Tool allowlist, budgets, streaming, cancellation, and validation of all pre-existing
  fields are unchanged.

### `src/harns/interfaces/desktop_api.py`
- `LocalChat` is constructed with `self._resolve_chat_context`.
- `_resolve_chat_context`: resolves each selected ID by actual repository identity:
  snapshots via `SQLiteResearchStore.get_snapshot` + `snapshot_projection` (pinned
  `start`/`end_exclusive` interval, actual `row_count`, `rejected` flag) — never the
  10-item workspace preview; runs via the verified `inspect_run` + the existing bounded
  `_chat_tool` projection (extracted to `_chat_run_projection`, unchanged output),
  which carries the actual run `request` (incl. its `as_of` cutoff), `run`, and explicit
  `summary_count`/`summary_preview_limit`.
- Missing records get `"status": "missing"`; integrity-failing ones `"status":
  "unverified"` with a sanitized code/message (reuses `_error`). Nothing is silently
  omitted; every submitted ID appears in the message.
- A rejected snapshot (prices is None) is fully discussable but explicitly marked
  `study_eligibility: rejected_snapshot_diagnostics_only`; no snapshot is ever marked
  eligible — study eligibility stays with the Python study gates.
- All additions are private methods; the public API surface and instance attributes are
  unchanged (existing method-set test still passes).

## Tests

- New `tests/test_local_chat_context.py` (20 tests): contract validation
  (malformed/duplicate/too-many/zero-UUID/non-string, canonicalization, count-0),
  labeled untrusted user-data placement before history, verified-run citations beside
  real model tool calls, explicit missing/unverified entries, missing resolver,
  16 KiB context bound, shared 64 KiB aggregate bound, no-context + empty-selection
  compatibility, freeze against mid-flight mutation, adversarial source text as data,
  streamed path via the real loopback SSE fixture, render bounds/labels.
- Additions to `tests/test_desktop_api.py` (7 tests): real snapshot+run resolution with
  pinned interval ("2026-01-02"/"2026-01-24") and actual run cutoff ("2026-01-23"),
  resolution beyond the 10-item workspace preview (snapshot and run), explicit
  missing/corrupt IDs (corrupt snapshot manifest, unsupported-policy run), rejected
  snapshot discussable without study eligibility, malformed context through the bridge,
  streamed bridge path with frozen selection.

Commands run (all via `rtk`):

- `uv run --offline python -m pytest tests/test_local_chat_context.py
  tests/test_local_chat.py tests/test_local_chat_streaming.py tests/test_chat_sessions.py
  tests/test_desktop_api.py -q` → **187 passed**
- `uv run --offline python -m pytest -q` (full suite) → **2016 passed, 31 skipped**
- `uv run --offline mypy` → **no issues in 283 files**
- `uv run --offline ruff check src tests` → **All checks passed**

Environment note: the shared `/Users/efe/projects/HARNS/.venv` lacks `psycopg`, so the
worktree-local `.venv` was synced offline from the existing `uv.lock` (no dependency or
project changes; `.venv/` is gitignored).

## Design decisions

- Resolution failures are reported inside the context message (explicit status per
  record) rather than failing the request: the model can discuss why evidence is
  missing/unverified, and nothing is silently dropped. Syntax failures still reject the
  request before any network use.
- The context message is JSON (label + one JSON object) so records stay data; the
  16 KiB/64 KiB bounds fail loudly instead of truncating financial facts.
- `LocalChat` stays storage-free; all repository access lives in `DesktopAPI`.

## Limitations / open points

- `result.context` returns the canonical validated (frozen) selection including IDs that
  resolved as missing/unverified; the UI (root's scope) decides how to display them.
- Runs are re-read per chat request (immutable records); no caching was added.
- T02/T03 UI-side features (citations panel, form handoff) and T04+ are out of scope.

## Git

Detached HEAD at `4a63604` (worktree), no commits made per instructions. Changed:
`src/harns/application/local_chat.py`, `src/harns/interfaces/desktop_api.py`,
`tests/test_desktop_api.py`; new: `src/harns/application/chat_context.py`,
`tests/test_local_chat_context.py`.
