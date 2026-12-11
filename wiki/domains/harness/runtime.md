# Harness runtime

The desktop, model router and external MCP clients submit bounded requests to
HARNS application services. Python checks source eligibility and calculates financial
results. The caller can select an advertised operation within its scope. HARNS
validates the arguments and retains the resulting evidence and operation identity.
[Authority decision](../../decisions/ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md)

| Entry point | Authority and recovery |
| --- | --- |
| Desktop study forms | Register the request and its submission identity before dispatch. Status inspection, cancellation and retry use the saved binding. [Study operations](study-operations.md) |
| Desktop chat | An explicitly configured action binds the request to the user's selected inputs. The model's conversational response is separate from the operation receipt. [Local chat](local-chat.md) |
| Model-directed studies | Match the model's chosen tool and arguments to the discovered schema and the operator's scope. Check the returned study identities before admitting evidence. [Routing contract](mcp-tools.md#local-model-directed-event-studies) |
| External clients | The stdio server exposes the same approved application operations. After a lost acknowledgement, retry the same request with its original attempt ID. [Client validation](mcp-client-validation.md) |

## Study model selection

Routing proposals and study interpretations share one configured model per HARNS
process. The default on supported Apple Silicon systems is the isolated MLX worker.
When `~/Library/Application Support/HARNS/models/harns-blended` is provisioned,
the desktop and local routing CLI select its pinned blended adapter. The managed
MLX chat server also loads it on startup. The desktop and routing CLI accept
the pinned reference adapter explicitly through `--study-adapter`.
[Adapter release and results](model-training-and-evaluation.md#blended-adapter)

The blended study protocol presents numbered registered calls and a compact
evidence decision. HARNS retains the model output, resolves a selection to the
original call, then runs the existing authorization and evidence checks.
Scopes with flexible windows use the full proposal because the model can
explicitly narrow a date range. Study strategy proposals also use the full schema.

Windows x64 uses its pinned local CPU worker. An operator can instead configure
the pinned PEFT adapter on a Qwen3.5-4B GPU endpoint, served in bf16 with vLLM or
in NF4 with Transformers exactly as in training.
[Serving recipes](../../../experiments/serving/README.md)

| Environment variable | Value |
| --- | --- |
| `HARNS_MODEL_BASE_URL` | OpenAI API root ending in `/v1`. Use HTTPS for remote hosts. HTTP is supported on loopback for tunnels or local tests. |
| `HARNS_MODEL_API_KEY` | Bearer token from a secret store |
| `HARNS_MODEL_NAME` | Served LoRA alias, for example `harns-course-pilot` |
| `HARNS_MODEL_ADAPTER_SHA256` | Lowercase SHA-256 of `adapter_model.safetensors` |
| `HARNS_MODEL_ADAPTER_CONFIG_SHA256` | Lowercase SHA-256 of `adapter_config.json` |
| `HARNS_MODEL_RUNTIME` | Serving numerics label: `remote_openai_vllm_bf16` (default) or `remote_openai_transformers_nf4`. It must match the endpoint, because an adapter trained on the NF4 base can decide differently on other weights |

Set the first five values, and the runtime label when it differs from the default, in the process that runs the desktop, evidence CLI or router,
and omit local study runtime and adapter path arguments. Unset the URL, token and
alias to select the local worker. Invalid configuration stops startup. Remote
requests use the same messages, per-turn token budget and 32 KiB worker response
cap as the local worker. The client sends temperature zero and
`chat_template_kwargs.enable_thinking=false`. It uses 10-second connect and
120-second socket I/O timeouts. Requests go directly to the configured endpoint
without redirects or failover. Endpoint failures withhold the result.

The endpoint receives the question, bounded routing context and approved evidence
projection for its respective turns. Tool execution, evidence admission and claim
verification stay in HARNS. Remote receipts record the configured runtime label, the
pinned base revision, the adapter repository and both PEFT hashes. The
`server_model` field holds the alias expected from the endpoint and checked on
every completion. The alias cannot establish which weights the endpoint loaded.
Use an endpoint operated by a trusted party. Credentials are transport headers and
stay out of retained model artifacts. Replay of a retained remote interpretation
requires the same configured profile and makes no inference request.

The router executes event studies through a typed, controller-owned `ResearchPlan`
(`src/harns/application/research_plan.py`). A model may return a single authorized tool call or an
explicit multi-study plan `{"plan":[{"name":...,"arguments":...,"depends_on":[...]}]}` within the
operator's enrolled grants and `MAX_STUDIES` budget. The controller validates every planned study
against the MCP schema, authorization scope, duplicate guards and acyclic dependencies before
dispatch, and tracks each study deterministically across `pending`, `running`, `completed`,
`failed` and `withheld` states.

When a multi-study scope declares required grants that are already operator-approved and
sufficiently specified (no `parameter_options` or `flexible_window` choices left to the model), a
premature `{"finish":true}` proposal does not terminate the plan: the controller records the
premature finish, appends the remaining sufficiently-specified required studies with
`origin="scope_completion"`, executes them in dependency order over MCP, and passes all committed
evidence to the configured study model for verified interpretation and grounded final synthesis.
Explicit model refusals (`{"refuse":true}`), unauthorized tool proposals, duplicate calls and
underspecified parameter choices are never overridden or fabricated; underspecified scopes retain
one bounded corrective retry after a premature finish and fail as `required_studies_missing` if
incomplete. Dependent studies are marked `dependency_failed` or `dependency_withheld` without
dispatch whenever an upstream study fails or is withheld.

The router also allows one corrective generation after a final section selection fails
verification. A corrected final selection still covers every study and selects at most five
distinct detail IDs per study. The controller preserves rejected prompts and proposals alongside
replacements, records `research_plan` and `orchestration` provenance in every routing receipt, and
separates raw model-only compliance from orchestration-assisted completion in evaluation metrics.
Replay checks any rejected final selection and reconstructs the final prompt from committed
evidence.

## Lifecycle and replay

The lifecycle journal records transitions, skips, actor attribution and artifact
references. Registered recipes check the financial meaning of the stage proofs.
A client-supplied role conveys no review authority. Supported descriptive study
policies can commit evidence, verify a structured interpretation, and bind an
authenticated disposition to closure. Reopening a closed episode checks the saved
records at the requested possession cutoff.
[Workflow control](workflow-control.md) · [Retained scenario reviews](scenario-recipes.md) · [Review and replay](ai-policy.md#19-human-review)

The controller can withhold a HARNS result. An external client's own conversation
has a separate lifetime and may contain unverified text. The evaluated model's ability
to choose the right tool on a fresh question requires an inference evaluation.
[Routing evaluation](model-training-and-evaluation.md#production-routing-evaluation)
