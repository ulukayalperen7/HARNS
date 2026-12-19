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

The ordinary desktop and CLI start with no study model provider. Financial
calculations, MCP, evidence checks and saved research work independently.
A new model interpretation or controlled chat request without a provider returns
an unavailable state. Saved attempts are checked against the retained evidence
and their historical model identities without inference.

The interpretation service combines a public, versioned model identity and a
bounded text-generation callback with the existing verifier. A provider adapter
will translate the request and response protocol while HARNS keeps its own tool
permissions and review rules. The separately configured, loopback-only
[Ollama conversation adapter](local-chat.md) remains available for local chat.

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
[Historical model research](model-training-and-evaluation.md)
