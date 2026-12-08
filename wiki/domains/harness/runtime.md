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
the pinned course adapter explicitly through `--study-adapter`.
[Adapter release and results](model-training-and-evaluation.md#blended-adapter)

The blended study protocol presents numbered registered calls and a compact
evidence decision. HARNS retains the model output, resolves a selection to the
original call, then runs the existing authorization and evidence checks.
Scopes with flexible windows use the full proposal because the model can
explicitly narrow a date range. Study strategy proposals also use the full schema.

Windows x64 uses its pinned local CPU worker. A course operator can instead configure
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

The router allows one corrective generation after a premature finish and one
after a final selection fails verification. Finish remains gated on completed
required studies. A corrected call goes through the same authorization and MCP
dispatch checks. A corrected final selection still covers every study and
selects at most five distinct detail IDs per study. The controller preserves
the rejected prompt and proposal alongside the replacement. Replay checks the
rejected final selection and reconstructs the corrective prompt from evidence.
Paired evaluations report these recovery attempts separately from initial
compliance and keep the existing case pass rules.

## Lifecycle and replay

The lifecycle journal records transitions, skips, actor attribution and artifact
references. Registered recipes check the financial meaning of the stage proofs.
A client-supplied role conveys no review authority. Supported descriptive study
policies can commit evidence, verify a structured interpretation, and bind an
authenticated disposition to closure. Reopening a closed episode checks the saved
records at the requested possession cutoff.
[Workflow control](workflow-control.md) · [Retained scenario reviews](scenario-recipes.md) · [Review and replay](ai-policy.md#19-human-review)

The controller can withhold a HARNS result. An external client's own conversation
has a separate lifetime and may contain unverified text. The course model's ability
to choose the right tool on a fresh question requires an inference evaluation.
[Routing evaluation](model-training-and-evaluation.md#production-routing-evaluation)
