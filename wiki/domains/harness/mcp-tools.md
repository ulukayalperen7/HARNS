# Local MCP access

The controlled route CLI accepts Turkish and English questions under the same
operator binding and response schemas. Use `--language tr` for Turkish verified
summaries and advice refusals in CLI output. The retained trace, evidence,
measurements and structured labels keep their original representation.
When a study is withheld at the quality gate, the CLI includes any source
blocking reasons from the bound lifecycle proof under `data_limits`.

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

The external stdio launcher defaults to discovery and retained reads. Add
`--mcp-capability write` to the client command only when that client should publish
measurements, start studies or modify the workspace. Price capture requires write,
acquire and network. A client that needs the scenario-review operation also requires
review and must still pass the application review rules. Capability flags are trusted
launcher arguments. Tool messages and model proposals cannot set them.

## Local model-directed event studies

The [routing entry point](../../../ui/desktop/route_study.py) uses the configured
[study model](runtime.md#study-model-selection) for tool selection and interpretation.
A routing turn receives the question, cutoff, snapshot aliases,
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
timezone. The interpretation turn receives the original question and the registered policy's
projection of the committed evidence. The existing interpretation verifier checks every
required measurement, caveat and scenario conclusion before returning a reviewable answer.
The technical, weekday and disclosure interpretation prompts at version 2 give the exact
measurement and caveat counts and clarify which subset determines the conclusion label.
The response schema and evidence checks are unchanged. Version 1 requests still replay.

The permitted subset comprises `start_weekday`, `start_technical`, `start_catchup`,
`start_disclosure_reaction`, `start_fx_stock`, `start_lead_lag_event` and
`start_pair_correlation_regime`. The fixed comparison's named evidence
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

| Study | Evidence this route can produce | Limitations |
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
preparing the binding. See the [sample question contracts](../research/evaluation/study-profiles.md).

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
No route grants data capture, network tools, file selection, order execution or approval.

Using the checkout's desktop MCP environment and the selected study runtime:

```shell
python ui/desktop/route_study.py --workspace PRIVATE_RESTORE --scope PRIVATE_SCOPE.json --study-adapter PINNED_LOCAL_ADAPTER --question "Compare weekday outcomes across the two periods for the selected issuer."
```

On Windows supply `--study-runtime LOCAL_CPU_RUNTIME` for the pinned CPU installation.
On Apple Silicon use the converted reference adapter with the pinned MLX installation.
For remote routing, set the [model environment](runtime.md#study-model-selection)
and omit `--study-adapter` and `--study-runtime`. Disconnect external networking
for offline evaluation. Use only financial questions and permitted inputs.
The workspace retains the question, model input and raw model output.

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
and the [strategy request](../research/evaluation/strategy-comparison.md#parameterized-price-arms)
under `strategy`. Omit event-study grants. The model can propose the enrolled
`run_backtest` call or refuse. HARNS owns the preceding preview, receipt
verification, risk gate and review preparation. For an A/B question declare
`required_arms: ["A","B"]`. A full A–E request must declare all five arms.
HARNS retains blocked comparison evidence and withholds conclusions whenever a
required arm is unavailable or breaches the risk limit.

The general research tools include `get_workspace`, `get_disclosure_catalog`, `get_research_context_catalog`, `capture_prices`, `quarantine_prices`,
`start_weekday`, `start_technical`, `start_catchup`, `start_disclosure_reaction`, `start_fx_stock`, `start_lead_lag_event`, `start_pair_correlation_regime`, `review_scenario`, `inspect_run`,
`get_measurement_catalog` and `get_measurement_summaries`. JSON schemas prohibit
extra request fields, and all calls pass through
the registered application handlers. Fixed comparison tools use the state checks below. Matching `attempt_id` and unchanged requests retain the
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

`start_lead_lag_event` accepts an `attempt_id` and two distinct ordered `snapshot_ids`
(trigger and target), `descriptive`, and `parameters` (`start`, `as_of`,
`trigger_lookback`, decimal-string `trigger_threshold`, `trigger_direction`, and
`forward_horizon`) to measure conditional target forward returns over `t+1..t+h`,
overlapping and non-overlapping distributions, unconditional baselines and committed
measurement evidence. Calculation version 2 withholds significance. The event windows and
unconditional baseline share observations, and disjoint forward windows alone do not establish
independence. Version 1 keeps its original diagnostics for exact replay of retained reports.
See the [Federal Reserve review of overlapping-return inference](https://www.federalreserve.gov/pubs/ifdp/2006/853/revision/ifdp853r.htm)
and the [NIST sign-test reference](https://itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm).

`start_pair_correlation_regime` accepts an `attempt_id` and two distinct `snapshot_ids`,
`descriptive`, and `parameters` (`start`, `split`, `as_of`, and `frequency` of `weekly`
or `daily`) to compare pre- and post-split Pearson/Spearman return correlations, Fisher
`z` significance, period cumulative returns and post-split drawdowns for both instruments.
When a routing scope sets `"narrative_explanation": true` alongside `answer_language`,
HARNS retains optional model commentary separately with an explicit unverified status.
The verified answer still uses the deterministic renderer and committed evidence selection.
A failed commentary response does not invalidate the verified result.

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
External coding agents may use cloud models; that is distinct from the local, offline model profile. Do not treat an external agent's narrative as a verified HARNS
report merely because it invoked an MCP tool.

References: [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk),
[HARNS authority](../../decisions/ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md), and
[local conversation](local-chat.md).

## Large retained results

Full technical inspection can exceed a client's model-context limit even when the
server returns the complete structured result. [Client evidence](mcp-client-validation.md)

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

## Fixed strategy workflow and state transitions

Settings and MCP discovery use the same 32-tool registry in the desktop launcher.
The fixed comparison uses the TUPRS target, its two declared sector peers
and its October 2024 execution window. Its identifiers and snapshot references survive
reconnection. The registered operations implement the responsibilities in §22.

| Research request | MCP tool and accessible evidence |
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
Historical pattern counts do not authorize trades.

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
the [staged frozen strategy inputs](../../../experiments/strategy-evaluation/compare_arms.py).
It uses three distinct stdio sessions and records each request and response in a
private directory. A fully automated test stops at `HUMAN_REVIEW`.
The authenticated closure path has a separate regression test with an injected
test reviewer.

### Executed comparison

The fixed-workflow runner checks stage order, risk-limit binding, pre-window reads and replay
after reconnect. The retained TUPRS episode has a delegated technical review. The
presenter did not record a device-authenticated disposition for that episode.
[Workflow runner](../../../experiments/acceptance/course_workflow.py) ·
[Results and review](../research/evaluation/bist-study-results.md#integrated-strategy-workflow)

For the CLI command, source runs, expected partial fill and closing risk assessment,
see the [retained shared-cash portfolio check](../research/backtesting/portfolio-risk.md#retained-portfolio-execution-check).

## Market-window measurements

`measure_market_window` accepts `snapshot_id`, inclusive ISO `start` and
`end`, explicit `descriptive`, `measurement`, and `parameters`. It uses
retained daily prices and the BIST session calendar. It never fetches prices.
Use `parameters: {}` for `ohlcv` or `performance`. OHLCV and event requests
cover at most 60 scheduled sessions. Performance supports complete windows up
to 3,700 calendar days. Dividend return is unavailable if a required dividend
field is unknown. Drawdown is a signed fraction from closing prices.

`rsi_bollinger_events` accepts `rsi_period`, `threshold`, `crossing`
(`above` or `below`), `bb_period`, `bb_multiplier`, `band` (`any`,
`touch_lower` or `touch_upper`), and unique positive `horizons` in sessions.
Threshold equality belongs to the prior side of a crossing. Band touches use
intraday lows or highs. A forward return is null when the requested horizon is
outside the window or contains a missing scheduled price. The event count is
accompanied by the number of sessions eligible for the crossing test.

The response pins the snapshot, prices, calendar and calculation receipt. It
carries the analytical state, missing sessions and warnings without implying
human review. `replay_market_window` takes a `receipt_id` and reproduces the
exact saved calculation using the original inputs.

```sh
harns --database PRIVATE_WORKSPACE/harns.sqlite market-window --request REQUEST.json
harns --database PRIVATE_WORKSPACE/harns.sqlite replay-market-window RECEIPT_UUID
```

An operator grant alone does not authorize a different currency from a single
explicit ISO currency/TRY pair in the question. The controlled FX router checks
the proposed parameter before dispatch, including compact menu choices expanded
to their original requests. This check validates a parameter and does not select
a tool or interpret alternate wording.


## Bounded planning in a registered scope

The model-action boundary accepts an exact JSON number for fields marked
`x-harns-exact-decimal` in the discovered tool schema. HARNS reads the original
digits directly and converts bounded numbers to fixed-point decimal text.
MCP arguments and reviewed training targets still require finite decimal
strings to preserve precision across JSON implementations. Authorization
compares the result to the enrolled grant. Unmarked fields retain their types
and values. Large exponents and long expansions are rejected. Receipts retain
the original proposal, the normalized proposal when applicable, the raw schema
check, and the exact dispatched arguments. Measure raw compliance separately
from normalized dispatch.

A grant may include operator-authored parameter_options. Each key is an enumerated
allowed path inside request.parameters. A value is an explicit nonempty list of
finite JSON alternatives, including the default. The model can combine permitted
alternatives in an exact name/arguments proposal. HARNS checks leaf values, the
resulting MCP schema and the existing financial use case. Existing flexible
start/split windows still require explicit enrollment. Snapshot IDs, source roles,
benchmark IDs, evidence mode, cutoff and attempt identity stay pinned. A grant can
execute once per episode, up to three grants. An overlapping match is rejected.
A finish requires at least one completed study and every operator-required grant.

Options cover weekday costs, technical indicator periods, pivots, volume thresholds
and study-policy-compatible horizons, catch-up threshold and reference type,
disclosure period comparison, and FX currency and sample size. Existing strategy
comparison execution remains separately scoped. Planning uses the normal full
request envelope even when a model supports the older compact menu protocol.
A subsequent call sees a bounded measurement preview and the prior study receipt.
A controlled composer follow-up can receive the last reproduced answer from its
own conversation, with the same scope digest and permitted grant indices.

For an operator scope with answer_language set to en or tr, a separate versioned
reference interpretation asks the model for the verified conclusion field only.
The verifier inserts approved measurements and caveats from committed evidence.
Final synthesis chooses sections and detail references. Every completed study
must appear once. Zero to five distinct references per study may be selected.
HARNS replays the evidence, renders numbers and unavailable values itself, and
includes all retained caveats, analytical state, evidence digests and pending
human-review status. Free-form claims and causal assertions are outside the
verified answer contract. The trace retains final prompt, response and rendered
text. replay_grounded_answer reproduces the final answer without inference.

## Technical structure and strategy window modes

The shared market-window MCP and CLI entry points now accept technical_structure
and rsi_band_backtest modes. These calculations can also be selected through
the desktop's scoped local tool loop. They produce immutable calculation receipts.
They are not registered controlled-study interpretation policies.

Technical structure uses explicit pivot span and RSI difference, a fixed
bandwidth ceiling, minimum squeeze duration, reentry window and forward horizons.
A divergence appears at confirmation, after the right pivot span is observed.
The squeeze test uses only bandwidth known by that session. Reentry is null when
a full monitoring window is unavailable and no return into the band was observed.
Breakout volume is relative to the requested volume baseline.

The backtest uses the existing next-open simulator and explicitly declared
chronological folds. A null hold duration chooses RSI crossing entry and
middle-band crossing exit. An integer hold chooses RSI with lower-band entry
and a fixed hold. Costs include commission and slippage. Each fold resets capital
and positions and returns net metrics, a buy-and-hold comparison, and the largest
absolute closed-trade PnL share. An explicit drawdown limit results in an
investigation state when breached. No hyperparameter search occurs in the folds.
