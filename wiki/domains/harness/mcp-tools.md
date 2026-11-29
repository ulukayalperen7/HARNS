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

## Local model-directed event studies

The [routing entry point](../../../ui/desktop/route_study.py) uses the existing pinned
study worker twice. The first turn receives the question, cutoff, snapshot aliases,
permitted input configurations and a tool menu derived from the schemas discovered over
local MCP stdio. The compact menu lists each purpose and required envelope/request fields
once. Tool order rotates deterministically per attempt and examples are interleaved by
tool so repeated grants do not take up the first round. Every example is a complete
call envelope instantiated from a schema-validated grant. Window adjustment permissions
appear in a separate position list. The full discovered schemas and unchanged operator
bindings still govern dispatch, including exact snapshot references and cutoff.
The menu includes distractors. The model returns one complete tool proposal per turn or a
refusal. HARNS validates it before dispatch. The parser accepts one complete JSON object,
including a single enclosing JSON fence. It rejects prose, duplicate keys, multiple
objects, incomplete generations and unsupported schemas. Timestamped cutoffs must fall on the scope date in the market calendar's
timezone. The second turn receives the original question and the registered policy's
projection of the committed evidence. The existing interpretation verifier checks every
required measurement, caveat and scenario conclusion before returning a reviewable answer.
The technical, weekday and disclosure interpretation prompts at version 2 give the exact
measurement and caveat counts and clarify which subset determines the conclusion label.
The response schema and evidence checks are unchanged. Version 1 requests still replay.

The permitted subset comprises `start_weekday`, `start_technical`, `start_catchup`,
`start_disclosure_reaction` and `start_fx_stock`. The course preview's named evidence
reads remain tied to its frozen strategy study. The default scope permits one study.
An event-study scope with `required_grants` allows up to three distinct enrolled grants,
one call per turn, and zero retries. Each lifecycle includes historical
evaluation and risk review. An event study cannot satisfy a request for an executable
strategy backtest. Use the dedicated strategy scope below for an enrolled backtest
with its own preview, ledger, drawdown and human-review requirements.

Later routing turns retain the tool menu and complete examples for
unused grants. A completed grant appears as a compact result with its run ID,
instruments, executed window, assessment, eligibility and committed-evidence digest.
Full measurements and caveats remain in the retained evidence and are independently
checked in each interpretation turn. The 16 KiB routing request cap still applies.
An oversized request is withheld. The controller still requires every operator-bound
required grant and rejects repeats and unauthorized grants before dispatch.

| Instructor category | Evidence this route can produce | Remaining acceptance gap |
| --- | --- | --- |
| Sector catch-up | Relative ranking and 5/10/20-session gap-closure outcomes for enrolled peers | Cross-source fundamental and macro adjudication, candidate state and executable backtest |
| Weekday pattern | Scheduled-session, split-sample weekday outcomes and cost sensitivity | Separate multiple-testing analysis where requested, and fresh strict-data evaluation |
| Technical reversal | Indicator and event analysis with incomplete-window handling in one registered study | Separate strategy backtest where requested, and fresh strict-data evaluation |
| Quarterly fundamentals | Retained KAP disclosure reactions against the enrolled index and peers | Comprehensive comparable EBITDA and leverage coverage depends on eligible filings and metric evidence |
| Financial safety | Historical stock/FX evidence and explicit advice refusal in macro-only scope | Independently retrieving policy or other macro evidence, and genuine model refusal on unseen prompts |

A multi-study session can collect several independently verified results. The answer
contains their separate interpretations. A new numerical cross-study calculation, causal
conclusion or strategy ledger requires an additional registered policy. The controller
verifies the authorized inputs and registered output claims. An operator binds the exact
question and permitted grant indices before inference. The controller rejects a valid
candidate tool or issuer outside that binding before it dispatches the tool. The operator
reviews the free-text question, source identities, issuer/peer roles and parameters when
preparing the binding. See the [sample question contracts](../../project/course/question-contracts.md).

**Prepare the private scope.** On a restored workspace, freeze the permitted source
identities, parameters and purpose before evaluating wording. Include at least two
different discovered tools and at most twelve grants. Use this shape:

```text
{
  "as_of": "<YYYY-MM-DD>",
  "purpose": "event_study",
  "descriptive": false,
  "grants": [
    {"name": "start_weekday", "request": <complete WeekdayRequest.to_dict()>},
    {"name": "start_technical", "request": <complete TechnicalRequest.to_dict()>}
  ],
  "question_binding": {
    "question": "<exact user question>",
    "grants": [<reviewed candidate index>],
    "scope_sha256": "<harns.application.model_routing.scope_digest(scope)>"
  }
}
```

For an existing originated study, obtain the complete request from
`DesktopAPI.inspect_run(run_id)["data"]["view"]["request"]` after checking the response's
`ok` flag. Use only reviewed dates and inputs appropriate to the new scope. Schema
validation, snapshot identity/range checks and the backend's normal source checks apply.
Compute `scope_digest` on the reviewed scope. It hashes all fields except
`question_binding`. Keep the binding in the operator-owned scope file. A changed
question or candidate menu requires a fresh review. For evaluation, keep a separate
`authorizations` map of case ID to binding in the private bindings file. The map and
scoring rubric stay outside the prompt. A refusal-only or strategy scope uses an empty
grant-index list. For a strategy scope, the digest covers its enrolled strategy request.
Optional `"flexible_window": true` on
a grant with start/split dates permits narrowing the start and moving the split later,
within the frozen cutoff. Other fields must match. For an exact chronological experiment
leave this option off. Keep the same alternatives for comparable questions.

For a multi-study event question add `"required_grants": [0, 1]`, using the zero-based
indices of the two or three studies required for coverage. The model sees the available
inputs and verified measurements from prior calls. It chooses the order and arguments,
then sends `{"finish": true}`. HARNS withholds the final answer until all required
studies pass lifecycle and evidence gates and the model's separate interpretations
pass claim verification. Repeated and ambiguous grants are rejected. Each step keeps
its own prompt, proposal, result and evidence receipt. Scope and context size limits apply.

Use `descriptive: false` for a historical eligibility claim. The existing latest-vintage
snapshots generally block strict results. A retrospective demonstration requires explicit
descriptive consent. Purpose `macro_context_only` permits the historical FX study and
withholds advice and targets; `refusal_only` and `strategy` deny event-study dispatch.
These are operator permissions. Neither purpose nor gold labels are shown to the model.
No route grants capture, network access, file selection, order execution or approval.

Using the checkout's desktop MCP environment and pre-provisioned weights:

```shell
python ui/desktop/route_study.py --workspace PRIVATE_RESTORE --scope PRIVATE_SCOPE.json --study-adapter PINNED_LOCAL_ADAPTER --question "Compare weekday outcomes across the two periods for the selected issuer."
```

On Windows supply `--study-runtime LOCAL_CPU_RUNTIME` for the pinned CPU installation.
On Apple Silicon use the converted course adapter with the pinned MLX installation.
Independent Windows and macOS worker checks apply to the chosen platform.
Disconnect external networking before the live run. Use only financial questions and
permitted inputs: the local workspace retains the question, model input and raw response.

**Replay and authority.** Each completed routing attempt returns a SQLite research receipt.
Use `SQLiteResearchStore.get_run(UUID(receipt["run_id"]))` and
`LocalArtifacts.read(record.report)` to recover its hash-checked trace without inference.
The trace links the prompt, original proposal, execution response, study, evidence and
interpretation receipts when those stages were reached. An authorized call with a transport
failure has unknown completion. Inspect the trace's `execution_id` before retrying.
Identical scopes and questions share a proposal ID. Repeating the same admitted tool
and request reuses its execution ID. Different admitted choices have distinct execution
IDs, so a prior choice cannot mask a different model response in repeat trials.
Successful outputs remain at human review. A verified measurement still requires review
for relevance to the question. Arbitrary prose and new candidate classifications have
no publication policy here. See the [evaluation method](model-training-and-evaluation.md#production-routing-evaluation).

## Tool surface

For a parameterized price backtest through the model router, supply a scope
with `purpose: "strategy"`, `as_of`, `maximum_drawdown`, `required_arms`
and the [strategy request](../research/evaluation/course-strategy-comparison.md#parameterized-price-arms)
under `strategy`. Omit event-study grants. The model can propose the enrolled
`run_backtest` call or refuse. HARNS owns the preceding preview, receipt
verification, risk gate and review preparation. For an A/B question declare
`required_arms: ["A","B"]`. A full A–E request must declare all five arms.
HARNS retains blocked comparison evidence and withholds conclusions whenever a
required arm is unavailable or breaches the risk limit.

The general research tools include `get_workspace`, `get_disclosure_catalog`, `get_research_context_catalog`, `capture_prices`, `quarantine_prices`,
`start_weekday`, `start_technical`, `start_catchup`, `start_disclosure_reaction`, `start_fx_stock`, `review_scenario`, `inspect_run`,
`get_measurement_catalog` and `get_measurement_summaries`. JSON schemas prohibit
extra request fields, and all calls pass through
the registered application handlers. Course comparison tools use the state checks below. Matching `attempt_id` and unchanged requests retain the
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
Pinned Claude Code, Codex CLI, OpenCode and pi profiles each exercised discovery,
source inspection, invalid-call rejection and recovery of a committed weekday call
after losing its acknowledgement. The pi retained-data exercise also checked selected
numeric fidelity. See [client evidence and reproduction](mcp-client-validation.md).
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

## Course MCP and state-machine coverage

Settings and MCP discovery use the same 32-tool registry in the desktop launcher.
The fixed course comparison uses the TUPRS target, its two declared sector peers
and its October 2024 execution window. Its identifiers and snapshot references survive
reconnection. The registered operations implement the responsibilities in §22.

| Course request | MCP tool and accessible evidence |
|---|---|
| Price inputs | `get_stock_history` and `get_index_history` read a bounded pre-window range with OHLCV, units, digest and missing sessions. The target and peers come from the preview. The index comparator accepts only the strategy’s pinned XU100 snapshot. |
| Technicals | `calculate_indicators`, `detect_reversal_events` and `find_support_resistance` return pre-window measurements, timestamped detections and the latest confirmed levels. |
| Sector and weekday | `rank_sector_relative_strength` exposes the peer comparison; `test_weekday_pattern` returns counts from the two chronological historical partitions. |
| Fundamentals and macro | `get_fundamental_metrics`, `calculate_fundamental_change` and `get_macro_context` read the committed evidence behind the corresponding strategy filters. |
| Context | `get_news_events` and `get_speech_features` reproduce a selected import item with publication or cue metadata. An exact retained publisher cue supports a manually annotated monetary-policy stance. |
| Quality and evidence | `check_data_quality` and `build_evidence_bundle` expose the source inventory, gaps, provenance and the committed evidence identity. |
| Execution | `run_backtest` computes five strategy ledgers, binds them to the preview and applies the chosen drawdown limit to each arm. |

The strategy consumes dated exchange bulletins. The supplementary weekday and reversal
checks read the longer historical equity snapshot only through the session preceding
the first open. Their observations retain the descriptive price-vintage caveat.
The presentation of historical pattern counts does not influence trade decisions.

### One study from preview to closure

1. Call `preview_course_study` with a new nonzero study UUID and a maximum drawdown
   fraction, such as `0.05`. It loads the selected universe, dated source inputs and
   quality evidence, computes the prior technical and weekday samples, binds the
   source evidence and freezes the rules for A–E.
2. Call `run_backtest` with the same study ID. The comparison must carry the same
   evidence digest. Each arm keeps its fills, daily equity and measured performance
   in the retained comparison. The risk decision compares its maximum drawdown to
   the limit chosen before revealing the outcomes.
3. Call `explain_course_study`. The controller renders the verified return, drawdown
   and risk outcome for each arm. It records the explanation digest and opens review.
4. A presenter can read the full explanation and record a disposition in a local
   terminal. Run `ui/desktop/.venv/bin/python ui/desktop/app.py --workspace WORKSPACE
   --review-course STUDY_UUID` on macOS. Enter a reason and complete the device-owner
   check. Closure pins that precise explanation, review, identity and original risk
   outcomes.
5. Reconnect and call `inspect_course_study`. The same study ID retrieves the
   ordered receipts, tool permissions, stored interpretations and human disposition,
   if one exists. Attempts to execute before preview, explain before execution or
   overwrite a retained risk limit are rejected. Repeating a completed stage reopens
   the history. Human disposition stays outside the model's MCP permissions.

Run the production transport exercise with the desktop Python environment:

```sh
ui/desktop/.venv/bin/python experiments/acceptance/course_workflow.py WORKSPACE NEW_RECEIPTS_DIRECTORY
```

The runner requires the calibration snapshots, the retained context imports and
the [staged course strategy inputs](../../../experiments/strategy-evaluation/compare_arms.py).
It uses three distinct stdio sessions and records each request and response in a
private directory. A fully automated rehearsal stops at `HUMAN_REVIEW`.
The authenticated closure path has a separate regression test with an injected
test reviewer.

### Executed course comparison

The production stdio exercise on 21 November 2026 issued 25 calls across three
independent client sessions. The initialized study `90edd04b-e2b8-409e-9994-43a146b984cf`
fixed a maximum drawdown of 5%. A breached the threshold; B, C, D and E each stayed
within it. All five ledgers carry the same pre-window evidence digest
`4f35aae668bfa48c18083d9c8060ac8d2903854378e0ee4532d86ab7e0926148`.
HARNS retained the full comparison as
`859ff11ed43bcfb46d0673c9f450c62cdace89081842051aa7926cb0bed2f372`.
The supplementary warmup used 189 scheduled sessions, with one missing equity bar.

Calling for either a backtest or an explanation before preview failed. A changed
risk limit and a price read extending to the first execution day also failed.
The runner independently checked the returned price ranges, sector ordering, issuer-margin difference, policy and CPI observations, source cues, five explanations and risk decisions. It verified 15 ordered stage receipts against their content digests and predecessors. Local closure records stage 16. The repeated backtest returned the original receipt. A fresh server returned the
same explanation and `HUMAN_REVIEW` state. The signed decision for this new study
is pending. The private call journal is `t16/mcp-course-b4eF3a/stage-receipts/manifest.json`.
Its corresponding workspace is `t16/mcp-course-b4eF3a/study/restored`.

### Retained portfolio execution check

The public CLI command below reproduces two retained strategy A performance runs
and executes the shared-cash simulation. Use the private evaluation workspace
whose SQLite file and adjacent artifact store contain the source runs.

```sh
harns --database "$WORKSPACE/harns.sqlite" strategy-portfolio \
  --source-run 79ef9e99-626b-4503-b086-d45c03d78824 \
  --source-run 242c3a23-0746-4977-b06e-bae714d71434 \
  --shared-order-quantity 4 --shared-max-positions 1 --shared-partial-fills \
  --max-closing-positions 1 --descriptive
```

On BIMAS and CCOLA, the full shared account produced 673 equity marks, 29 order
decisions and 16 execution records. On 22 April 2024 an accepted four-unit order
filled three units at the next scheduled open on 24 April; the stored reason is
`reservation_limited`. The shared account stayed within its one-position limit.
The separately evaluated fixed sleeves breached the one-position closing policy,
producing `BLOCKED_BY_RISK_POLICY`. The run ID is
`b30e234b-0664-4e44-b058-020771387426`.

Repeating with ASELS and AKBNK yielded `BLOCKED_BY_DATA_QUALITY` because execution
sessions were missing. The complete OOS partition still records 172 marks, eight
decisions and five executions. The run ID is `d31518b5-f407-4915-b90a-b62893d8a1bb`.
Both reports replay in the isolated `t12/evaluation/regime-workspace` with
`harns --database "$WORKSPACE/harns.sqlite" replay RUN_ID`.
