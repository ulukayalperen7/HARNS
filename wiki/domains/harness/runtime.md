# Harness runtime

The desktop, local model router and external MCP clients submit bounded requests to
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
