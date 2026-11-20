# Local MCP access

The desktop bundle includes an MCP stdio server using the official Python SDK2.3.0.
Open Settings → MCP → Copy server configuration to obtain the actual executable and
workspace arguments for the running installation. The host supplies the command; no
conversation can change it. In development, the equivalent invocation is:

```sh
python /absolute/path/HARNS/ui/desktop/app.py --mcp --workspace /absolute/private/workspace
```

Install the core from this checkout and `ui/desktop/requirements.txt` in that interpreter.
The frozen macOS executable accepts the same `--mcp --workspace ...` arguments without
opening the graphical interface. Client configuration formats differ; copy its command
and argument array into the stdio-server section of your selected MCP client. The
copied `mcpServers` JSON is a common configuration envelope, not proof that every
coding-agent client has been exercised.

## Tool surface

The server exposes `get_workspace`, `get_disclosure_catalog`, `get_research_context_catalog`, `capture_prices`, `quarantine_prices`,
`start_weekday`, `start_technical`, `start_catchup`, `start_disclosure_reaction`, `start_fx_stock`, `review_scenario`, `inspect_run`,
`get_measurement_catalog` and `get_measurement_summaries`. JSON schemas prohibit
extra request fields, and all calls pass through
the same strict DesktopAPI and application gates. Matching `attempt_id` and unchanged requests retain the
same registered-handler retry semantics as desktop actions. The server exposes no shell, SQL, arbitrary
file access, model process control, client-asserted role or human approval action.

`start_catchup` accepts an `attempt_id` and a request with two to eight
ordered `snapshot_ids`, explicit `descriptive`, and `parameters` containing
`start`, `as_of`, `split` (a date or null), a decimal-string `lag_threshold`,
and `reference` (`selected_group` or `other_peers`). It returns the verified
lifecycle view and operation ID. The same attempt and unchanged inputs resume
or reopen that operation. Source eligibility and candidate gates apply.

`get_disclosure_catalog` reads retained KAP filing references and reusable study
inputs. `start_disclosure_reaction` accepts an `attempt_id` and the exact
[disclosure request](../research/commands.md#controlled-disclosure-studies).
It returns the verified lifecycle view and operation ID. Use the same attempt
and unchanged selection to retry. File and issuer-manifest import are local desktop
actions.

`get_research_context_catalog` returns bounded metadata for retained FX reports, macro
bundles and source selections. `start_fx_stock` accepts an `attempt_id` and the exact
[FX-stock request](../market-data/macro-context.md#controlled-fx-stock-studies). Optional attachments
have their own approval and cutoff gates. Text excerpts are untrusted external claims.

Stdout carries protocol messages only. Provider diagnostics go to stderr. The official
SDK owns transport framing and protocol negotiation; HARNS does not implement a custom
wire protocol. Tool annotations describe read-only and idempotent behavior, without
granting authority beyond the application handlers.

Tests exercise the actual SDK subprocess client, discovery, valid empty-workspace
reads, malformed nested requests, unknown tools and attempted authority injection.
Actual pi1.5.2 sessions with GLM5.2 and GPT5.6 Luna additionally verify discovery,
inspection, selected numeric fidelity and the documented GLM origination/retry/quality
cases. See [external-client evidence and reproduction](mcp-client-validation.md).
These checks do not certify Claude Code, Codex or OpenCode profiles, client reconnect
behavior, every scenario or the final offline system.
External coding agents may use cloud models; that is distinct from the course's local,
offline model profile. Do not treat an external agent's narrative as a verified HARNS
report merely because it invoked an MCP tool.

References: [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[HARNS authority](../../decisions/ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md), and
[local conversation](local-chat.md).

## Large retained results

Full technical inspection can exceed a client's model-context text limit. A successful MCP
result and a truncated model-visible view are distinct outcomes. The tested pi direct
view shortened a2.17MB report; code mode accessed its complete structuredContent and
returned the24 selected rows, matching the direct baseline in both tested models.
For weekday and technical studies, call `get_measurement_catalog` with the lifecycle
`run_id` and use its `report_digest` in `get_measurement_summaries`. Send
`filters` containing `family`, `cohort`, `period` and `horizon`. Use null for
any unfiltered field. Weekday summaries support period selection. Request a
zero-based `offset` and a `limit` of 1 to 20. The application response is capped at 16 KiB.
Follow `next_offset` when the byte limit or page size shortens a page.

Each row preserves the report's zero-based summary index, fields and decimal strings.
The response includes the lifecycle and financial run IDs, snapshot IDs and summary
counts. A quality block has its own status and reasons. An invalid combination or
changed digest returns an error. Opening measurements does not grant approval or
create a calculation. Native chat's pinned actions and durable receipts remain local.
