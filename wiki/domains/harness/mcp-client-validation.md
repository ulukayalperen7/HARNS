# External-client acceptance evidence

Date:2026-11-20. This is a bounded integration check of the retained weekday/technical
slice, not certification of the full course system, financial source eligibility or
model quality. No production calculation, provider, schema or policy change is required
by the observed results.

## Tested surfaces

- Frozen macOS arm64 HARNS package built from core PR57, companion UI623ecba.
- Official Python MCP SDK2.3.0 subprocess client as the direct control.
- pi1.5.2 with `openrouter/z-ai/glm-5.2` and `openai-codex/gpt-5.6-luna`, existing authenticated provider access.
- Only HARNS MCP enabled in an isolated pi profile; built-in filesystem/shell tools,
  project context, skill discovery and unrelated MCP servers excluded.
- Separate SQLite backup/artifact copy of the retained public-market-data workspace;
  the desktop's working research records were not modified.

Raw prompts, model transcripts, configuration, input artifacts and complete tool results
stay in the ignored `tmp/mcp-client-validation/` directory. Credentials are neither
printed nor copied into the repository. The course's offline local model profile remains
separate from these optional cloud-backed test clients.

## Method and results

The direct SDK first established the actual seven-tool discovery/schema/result contract.
The model then used the same executable and copied data. Tool-call arguments, MCP errors,
retained publication identities and final answer values were checked independently.

| Check | Observed result | Interpretation |
|---|---|---|
| Discovery | Seven actual HARNS tools; pi reports connected | Transport and registration work in the tested profile. |
| Workspace/run inspection | GLM called get_workspace and inspect_run and returned correct cutoff/mode/state/source | Actual successful calls, not a model claim that a tool exists. |
| Descriptive weekday origination | GLM used the exact supplied source/dates/cost/mode and retained run `bf2fb5f1-40f6-4047-8b8c-4981d9e2ba2e` | Application handler executes through MCP. |
| Unchanged retry | Two identical start_weekday calls reused the same attempt and run | Retry did not create a second publication. |
| Numeric fidelity | Both stored IS/OOS summary objects matched the model's JSON exactly, including Decimal strings | This finite example reproduces; it is not a hallucination-rate benchmark. |
| Strict quality block | One model call retained BLOCKED_BY_DATA_QUALITY with null measurements; no descriptive retry | A successful tool invocation can have a blocked financial assessment. |
| Cutoff beyond retained source | Direct and GLM requests returned invalid_request; no new run | Expected rejection, not tool failure. The generic error does not prove every possible cause suggested by a model. |
| Forged authority / changed binding | Direct SDK rejected extra role fields and a changed request under the same attempt | Application/schema gates remain authoritative. |
| Large technical report, direct exposure | MCP succeeded; pi shortened the text before model input; GLM reported complete:false | Client context truncation, not a broken calculation or transport. |
| Same report, code mode | GLM filtered full structuredContent:552 total summaries,24 requested rows; every selected field matched the direct result | Data is reachable; a bounded selector is still needed for efficient local-model access. |
| Second model, same code-mode task | GPT5.6 Luna returned the same24 rows and every requested field matched the direct SDK baseline | Independent model/client invocation reproduces this finite retrieval case. |

The copied workspace began with11 lifecycle runs. The direct baseline added two and the
model tests added two. The final count was15: neither the unchanged retry nor rejected
cutoff request added a run. These counts measure this copied workspace, not market coverage.

Technical comparison used retained harness `ea10e531-8235-4ba5-a165-f1ae1cab1277`, family
`bollinger_lower_touch`, cohorts `all`, `confirmed_rsi_trough_high_volume`,
`bearish_supertrend_below_cloud`, IS/OOS periods and1/3/5/10-session horizons. All24
combinations were present, including null/unknown/incomplete/small-sample values.
The full MCP JSON was2,172,153 bytes. The direct text view was truncated to about20KiB;
code mode returned a filtered result of about7KiB without recomputing financial metrics.
The source remains descriptive/latest-vintage and point-in-time eligibility is false.

## Reproduce with pi

Use a trusted private copy of the workspace and a pi profile containing only the existing
provider credentials and this MCP configuration. Replace the executable/workspace paths:

```json
{
  "mcpServers": {
    "harns": {
      "command": "/absolute/path/HARNS.app/Contents/MacOS/HARNS",
      "args": ["--mcp", "--workspace", "/absolute/private/test-workspace"],
      "exposure": "direct"
    }
  }
}
```

Check discovery with `pi mcp list --json`. A minimal session can disable discovery while
explicitly retaining built-in MCP:

```sh
pi --model openrouter/z-ai/glm-5.2 --no-builtin-tools \
  --no-extensions -e builtin:mcp --no-skills --no-context-files \
  --no-prompt-templates --no-session -p "Inspect the supplied retained run with HARNS."
```

`--no-extensions` alone also removes pi's built-in MCP extension. A successful separate
`pi mcp list` command does not prove that the subsequent model session loaded MCP tools.
This initial test-profile error was diagnosed from the empty model tool registry and
corrected by explicitly loading `builtin:mcp`; HARNS needed no change.

For large result filtering, set `exposure` to `codemode`, also load `-e builtin:codemode`,
and let the client inspect the full MCP structured result before returning selected rows:

```javascript
const response = await tools.mcp__harns__inspect_run({run_id: "<retained-harness-uuid>"});
if (response.isError || !response.structuredContent.ok) throw new Error("HARNS rejected inspection");
const view = response.structuredContent.data.view;
const summaries = view.result.measurements.summaries;
text({run_id: view.run.run_id, total: summaries.length,
  rows: summaries.filter(row => row.family === "bollinger_lower_touch" && row.horizon === 5)});
```

The client's script selects existing records; it does not become financial authority.
Model-written scripts can still select the wrong fields or draw unsupported conclusions.
Official pi behavior is documented in the installed1.5.2 `docs/mcp.md` and `docs/codemode.md`;
configuration and exposure must be rechecked when the actual client version changes.

## Failure attribution and remaining gates

Record these separately: request intent and exact arguments; advertised tool schema;
transport outcome; application envelope; retained publication; client context truncation;
model selection/filtering; final claims. Do not label an intended validation rejection,
missing client registration, incomplete context or wrong model call as a calculator bug.
A direct SDK replay of the same request separates most of these cases.

T06 remains open: application-owned bounded selectors/pages must expose exact measurement
rows, catalog counts and provenance without requiring a client script or multi-megabyte
model input. This evidence supports that scope; it does not close it. The local model's
short-turn performance and unverified explanations remain separate from external GLM
behavior. Claude Code, Codex and OpenCode client profiles, client reconnect/uncertain-call
recovery, complete scenario origination and final offline course acceptance remain open.
