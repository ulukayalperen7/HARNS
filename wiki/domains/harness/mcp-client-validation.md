# External-client acceptance evidence

These exercises test the desktop MCP server from external clients. Each result
applies to the named client and data profile. Use the server's
[current tool surface](mcp-tools.md#tool-surface) for discovery.

## Retained-data exercise

The retained weekday and technical exercise compared pi's responses with a direct
SDK call against a private copy of the workspace. An unchanged weekday request reused
its run. A strict request withheld measurements and a request beyond the source
cutoff was rejected. For large technical reports, the client could truncate the
model-visible text after the server returned the full structured result. Use the
[bounded selectors](mcp-tools.md#large-retained-results) for row-level questions.

### Check numeric fidelity with pi

1. Point pi and a direct Python MCP SDK client at the same HARNS executable and
   private workspace copy. In the SDK, call `inspect_run` for lifecycle run
   `ea10e531-8235-4ba5-a165-f1ae1cab1277`. Set `payload = result.structured_content`
   and check that `payload["ok"]` is true. Use
   `payload["data"]["view"]["result"]["measurements"]["summaries"]` as the baseline.
2. Select `bollinger_lower_touch` rows for the `all`,
   `confirmed_rsi_trough_high_volume` and `bearish_supertrend_below_cloud` cohorts,
   in both `in_sample` and `out_of_sample`, at horizons of 1, 3, 5 and 10 sessions.
3. Make the same call in pi with MCP exposure set to `codemode`. Filter the full
   `structuredContent` before returning the selected rows to the model. Compare
   the model-visible rows and its returned JSON with the SDK selection by family,
   cohort, period and horizon. Require all 24 combinations and exact field values,
   including decimal strings, nulls, unknown and incomplete counts, and small-sample flags.

To attribute a failure, compare the advertised schema, actual arguments, transport
response, application envelope, retained publication and final model-visible text.
A client's claim of a completed operation needs a matching server receipt.

## Client profiles and recovery

The [lost-acknowledgement runner](../../../experiments/mcp-clients/client_profile.py)
checks recovery using each coding-agent CLI, its provider model and the checkout's
HARNS MCP subprocess on macOS. Each profile had its own synthetic price snapshot, fresh
SQLite workspace and caller-generated attempt ID. No provider acquisition was needed.

| Client | Model | Source read and invalid date | Lost acknowledgement and recovery |
|---|---|---|---|
| Claude Code 2.1.329 | claude-haiku-5-5 | Passed | One financial result and one lifecycle run |
| Codex CLI 0.171.0 | gpt-5.6-luna | Passed | One financial result and one lifecycle run |
| OpenCode 2.3.2 | openai/gpt-5.6-luna | Passed | One financial result and one lifecycle run |
| pi 1.6.0 | openai-codex/gpt-5.6-luna | Passed | One financial result and one lifecycle run |

Each model read the workspace and submitted a date outside the retained source. HARNS
returned `invalid_request`. The model then submitted the valid weekday request. A
stdio relay waited for the actual successful response, recorded its lifecycle UUID
and closed the transport before forwarding that response. A fresh CLI session
rediscovered the server and retried with the saved attempt ID and exact request.
The runner compared the retry UUID to the discarded response, checked a successful
`inspect_run` of that UUID, and counted persisted lifecycle and financial results
in SQLite. A new client session and an explicit retry are part of this recovery
procedure. The experiment does not measure automatic reconnection within a live chat.

### Reproduce

Install the exact CLI versions above, sign in using the appropriate provider profiles
and install the checkout development dependencies plus the desktop MCP requirements.
From the repository root, supply a fresh private output directory for each client.

```sh
root=$(mktemp -d)
for client in claude codex opencode pi
do
  .venv/bin/python -m experiments.mcp-clients.client_profile "$client" "$root/$client" || exit 1
done
```

The runner checks the installed version before calling the provider. It writes the
synthetic inputs, protocol trace, model stdout/stderr and checked summary outside Git.
The default MCP interpreter is `ui/desktop/.venv/bin/python`. Use `--server-python` for
another environment with the same HARNS and MCP dependencies. The relay applies only
during acceptance. For everyday use, configure the HARNS server directly.

Claude Code takes an explicit strict MCP configuration. Codex accepts per-run stdio
settings. pi uses an isolated profile with direct MCP tool exposure. For OpenCode
2.3.2 the profile uses `mcp.servers.harns`, a local command array and native tool
exposure. The runner sets both the subprocess working directory and `PWD` to the
isolated profile directory. OpenCode's noninteractive command resolves the session
location from `PWD`. [OpenCode MCP configuration](https://opencode.ai/docs/mcp-servers/)
and [version-pinned CLI source](https://github.com/anomalyco/opencode/blob/v2.3.2/packages/cli/src/run/run.ts).
