# Local MCP access

The desktop bundle includes an MCP stdio server using the official Python SDK2.3.0.
Open Settings → MCP → Copy server configuration to obtain the actual executable and
workspace arguments for the running installation. The host supplies the command; no
conversation can change it. In development, the equivalent invocation is:

```sh
python /absolute/path/HARNS-UI/desktop/app.py --mcp --workspace /absolute/private/workspace
```

Install the matching HARNS core and `HARNS-UI/desktop/requirements.txt` in that interpreter.
The frozen macOS executable accepts the same `--mcp --workspace ...` arguments without
opening the graphical interface. Client configuration formats differ; copy its command
and argument array into the stdio-server section of your selected MCP client. The
copied `mcpServers` JSON is a common configuration envelope, not proof that every
coding-agent client has been exercised.

## Tool surface

The server exposes exactly seven financial actions: `get_workspace`, `capture_prices`,
`quarantine_prices`, `start_weekday`, `start_technical`, `review_scenario` and
`inspect_run`. JSON schemas prohibit extra request fields, and all calls pass through
the same strict DesktopAPI and application gates. Matching `attempt_id` and unchanged requests retain the
same registered-handler retry semantics as desktop actions. The server exposes no shell, SQL, arbitrary
file access, model process control, client-asserted role or human approval action.

Stdout carries protocol messages only. Provider diagnostics go to stderr. The official
SDK owns transport framing and protocol negotiation; HARNS does not implement a custom
wire protocol. Tool annotations describe read-only and idempotent behavior, without
granting authority beyond the application handlers.

Tests exercise the actual SDK subprocess client, discovery, valid empty-workspace
reads, malformed nested requests, unknown tools and attempted authority injection.
Actual pi1.5.2 sessions with GLM5.2 and GPT5.6 Luna additionally verify discovery,
inspection, selected numeric fidelity and the documented GLM origination/retry/quality
cases. See [external-client evidence and reproduction](MCP_CLIENT_VALIDATION.md).
These checks do not certify Claude Code, Codex or OpenCode profiles, client reconnect
behavior, every scenario or the final offline system.
External coding agents may use cloud models; that is distinct from the course's local,
offline model profile. Do not treat an external agent's narrative as a verified HARNS
report merely because it invoked an MCP tool.

References: [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[HARNS authority](adr/0005-harns-owned-harness-and-controlled-ai-boundary.md), and
[local conversation](LOCAL_CHAT.md).

## Large retained results

Full technical inspection can exceed a client's model-context text limit. A successful MCP
result and a truncated model-visible view are distinct outcomes. The tested pi direct
view shortened a2.17MB report; code mode accessed its complete structuredContent and
returned the24 selected rows, matching the direct baseline in both tested models.
Application-owned bounded measurement selectors remain T06 work. Native chat's pinned
per-message action and durable operation receipts are not additional public MCP tools.
