# HARNS-owned harness and external clients

The user chooses a HARNS-owned, task-optimized agent harness alongside optional access
from Claude Code, Codex, OpenCode and pi. Hermes is also an architectural reference.
Financial control belongs to HARNS for every caller. External-client integration is a
subsequent milestone; this document does not claim any tested client connection.

This implements the direction of [ADR0005](../../decisions/ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md)
and [ADR0006](../../decisions/ADR-0006-immutable-research-history-and-explicit-replay.md).
[AI_AND_HARNESS](ai-policy.md) owns lifecycle/evidence policy. The current
[deterministic acceptance boundary](../../project/course/deterministic-acceptance.md) still applies.

## Primary-source inspection

Inspected November 20, 2026. Local help/version observations: Codex 0.170.0,
OpenCode 2.2.6 and pi 1.5.2. Current official documentation can describe features beyond
an installed version. Integration must pin and test its actual client/protocol versions.
No client configuration, package installation or model deployment is part of this work.

| Reference | Documented mechanism | HARNS design consequence |
|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/how-claude-code-works) | Model-driven tool loop, context management, extensions and compaction. [Hooks](https://code.claude.com/docs/en/hooks) provide event-specific control. | Keep the model/provider separate from execution. Client hooks can improve interaction; financial enforcement stays in HARNS. |
| [Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/) | Iterative model/tool execution with managed context. [MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli) offers external tools; [App Server](https://learn.chatgpt.com/docs/app-server) embeds the agent runtime. | Exposing HARNS tools is a smaller boundary than embedding a coding-agent runtime. Conversation history does not replace measured research records. |
| [OpenCode agents](https://opencode.ai/docs/agents/) | Agent profiles and child sessions have their own permissions. [MCP configuration](https://opencode.ai/docs/mcp-servers/) supports tool exposure and client metadata. | Parent profiles and session IDs cannot establish HARNS authorization. A child or Code Mode caller must pass the same application checks. |
| [Hermes architecture](https://hermes-agent.nousresearch.com/docs/developer-guide/architecture) | Separate agent, provider, registry, context engine and session persistence. [Memory](https://hermes-agent.nousresearch.com/docs/user-guide/features/memory) has a prompt-facing lifetime distinct from persisted updates. | Reuse the separation of responsibilities. Agent-edited memories and summaries remain working context, without permission to alter approved evidence or policy. |
| [Pi runtime](https://docs.pi.dev/latest/how-pi-works) | Session tree, compaction and extension mechanisms. Current [MCP](https://docs.pi.dev/latest/mcp) supports native client access and avoids automatic tool-call retries; [extensions](https://docs.pi.dev/latest/extensions) can mutate call arguments/results. | Validate the request received by HARNS, regardless of client validation. Recover uncertain calls by operation identity rather than assuming they did not run. |

The following architecture is our inference from these mechanisms and the course/user
requirements, rather than a guarantee supplied by any vendor. No framework is selected
as an implementation dependency by this comparison.

## Responsibility boundaries

```text
Local course model
      |
HARNS agent runtime (planned)
      |
      +------------------------------+
                                     |
External coding-agent clients         |
      |                              |
MCP adapter (planned) ----------------+
                                     |
                        HARNS application authority
                        recipe / tool / run permissions
                        temporal and data-quality checks
                        deterministic analysis / backtests
                        evidence / risk / claim verification
                                     |
                        immutable research and review records
```

The HARNS runtime will own model interaction, bounded action selection, relevant-context
construction, budgets and recovery decisions. It will use existing financial application
services. A model can propose an allowed analysis or request missing inputs; it cannot
change quality flags, skip mandatory evaluation or approve its own authority.

Fixed financial dependencies stay executable code. Model-selected optional diagnostics
must satisfy the same prerequisites. Selection of a recipe is not permission to reorder
its mandatory tools. Source claims, model memory, skills and tool-result text are data,
not commands that can redefine the policy.

Every adapter validates schemas, identity, run state, analysis cutoff, quality, evidence
requirements and operation IDs at the HARNS boundary. A client-supplied role such as
`human` is attribution, never authentication. A future approval adapter must map a trusted
identity to an explicit capability; lifecycle mutation methods are not public MCP tools.

HARNS can enforce its own calls and withhold an unverified HARNS report. It cannot certify
everything an independent coding agent says in its own chat. Client-generated narrative
must stay distinguishable from a HARNS-verified report.

## Optimization for the local financial model

- Expose the task-relevant tool subset and concise, versioned descriptions.
- Supply bounded evidence summaries with addressable original artifacts; preserve
  supporting and contradictory evidence outside the model's context window.
- Keep arithmetic in deterministic tools and validate verifiable claims before release.
- Use a bounded model/action loop with explicit stop/failure behavior and measured budgets.
- Generate training/evaluation examples from actual controlled workflows, retaining
  document/time splits and unseen question permutations.

These are design targets. Improvement requires measured base/tuned-model and harness
comparisons; fewer tools or a state machine alone does not prove lower hallucination.
Conversation compaction is not immutable evidence retention. Session persistence is not
exactly-once execution of external effects. A lost tool response can follow a successful
operation, so completion/retry must be resolved from authoritative retained records.

## Incremental implementation

| Step | Deliverable and acceptance |
|---|---|
| 1 — Durable control foundation | Typed lifecycle transitions, pinned rule/configuration versions, transactional event/header journal, concurrency-safe retries and read-only inspection. Verify restart, conflicts and blocked diagnostics using retained real-source results. |
| 2 — Domain recipes and tools | Bind the four scenarios and macro investigation to trusted application handlers. Validate actual parameters, tool dependencies, cutoff and quality; apply the same adversarial contract tests without a model. |
| 3 — Evidence, verification and review | Commit typed evidence, preserve contradictions, verify numerical/provenance claims, authenticate human review, and add append-only review/memory records. No source approval inferred from a successful tool call. |
| 4 — HARNS agent runtime | Implement a provider-independent bounded model/tool loop, context selection and recovery, first against scripted actions, then an unchanged local-model baseline. Fine-tuning is separately evaluated. |
| 5 — External clients | Add MCP over the same application authority and test Claude Code/Codex/OpenCode/pi profiles, reconnects, malformed calls, cancellation and evidence lookup. Host-specific setup must not weaken server rules. |
| 6 — Evaluation and delivery | Measure numerical hallucination, invalid calls, unsupported conclusions, rule violations and repeatability. Keep strategy A–E, harness A–E and base/tuned-model comparisons separate. |

The fully offline course profile uses the local model and locally available evidence.
Optional cloud-backed coding-agent clients are a separate usage profile; their availability
does not demonstrate offline operation. No external-client integration is implemented here.

## Current implementation limit

Step 1 supplies the lifecycle journal and `harns harness-history`. The bounded first
part of step2 adds [registered retained-scenario reviews](scenario-recipes.md), with exact
reproduction, quality stops, conservative reference admission and resumable receipts.
The [weekday product slice](../research/events/weekday-analysis.md) also originates a new deterministic study
from a retained snapshot, under its own pinned lifecycle, and exports a local HTML report.
Other request kinds and network acquisition remain separate. Trusted in-process
composition attributes transitions; the API is not an external authentication system.
Generic lifecycle validation checks order and artifact integrity; registered recipes
own the semantic verification of their financial stage proofs.
Rules version 1 is pinned independently from a named recipe's version; unsupported rule
versions fail explicitly. Future rule implementations must preserve retained replay.

Normal progression stops at HUMAN_REVIEW_PENDING. CLOSED requires a separate human-review
adapter. Source eligibility, semantic evidence commitment, scheduling, bounded model calls,
MCP and a finished canonical ResearchRun aggregate are not supplied by this foundation.
FAILED/CANCELLED retain actor/time/state and optional diagnostic artifacts; richer operational
reason codes belong to the recovery layer. Lifecycle attempts are unique within their own
repository, separate from snapshot and completed-calculation attempt namespaces.

The database adapter assumes trusted SQL access. Application guards validate event meaning;
journal integrity checks detect inconsistent direct SQL additions rather than turning
database write privileges into an untrusted-client permission boundary.


## Desktop conversation and MCP adapter

The [desktop client](../desktop/bridge.md) originates weekday, technical, catch-up, disclosure
and FX-stock studies through pinned deterministic lifecycle recipes. [Local conversation](local-chat.md) uses a
bounded MLX/Ollama tool loop with workspace/run/capability reads and one explicitly
configured weekday/technical action per message. User-selected settings bind the durable
operation; Stop and operation receipts are independent from generated prose. Model text
is unverified conversation, not an approved workflow explanation.
The [MCP stdio adapter](mcp-tools.md) shares the same application services. The
[client validation record](mcp-client-validation.md) describes the exercised pi session and
remaining client gaps. Verified descriptive FX-stock evidence supports structured claims
and authenticated closure. Broader coverage and model adaptation/evaluation remain open.
