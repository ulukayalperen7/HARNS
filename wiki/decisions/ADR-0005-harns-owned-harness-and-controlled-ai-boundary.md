# ADR 0005 — HARNS-Owned Harness and Controlled AI Boundary

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

Reasoning roles and external AI clients must not grant their own permissions, bypass quality gates or replace measured facts with narrative. The course requires stateful control, deterministic services, evidence and MCP exposure. HARNS chooses to own these controls independently of model vendors and agent frameworks.

## Decision

HARNS owns orchestration, lifecycle state, permissions, gates, retries, cancellation and evidence workflow. Deterministic tools calculate; agents interpret approved inputs. AI does not own financial truth or workflow permissions, and cannot approve its own new authority.

Evidence selection follows recorded policy and preserves material contradictions. Verifiable numerical/provenance claims must undergo deterministic verification before an AI explanation is accepted. Failed verification cannot alter the underlying measured result or publish an unsupported explanation as approved.

Specialized reasoning roles do not require independent autonomous agent processes. Agent frameworks remain optional/deferred and must not replace HARNS-owned contracts if introduced later.

MCP is an external adapter over approved HARNS application capabilities, not an internal communication architecture. MCP calls must pass the same harness permissions, state checks and gates as local calls.

Course experiments with weaker controls are isolated evaluation modes with labeled outputs, not normal production behavior or permission bypasses.

## Alternatives Considered

- Agent/framework-owned orchestration: transfers control semantics to an external runtime.
- Prompt-only safeguards: do not enforce state, permissions or artifact requirements.
- Direct MCP access around application controls: creates an inconsistent authorization path.
- Autonomous processes for every reasoning role: adds coordination complexity without a current need.

## Rationale

Keeping control in HARNS makes the same research rules apply across interfaces and models. Combining the MCP boundary here records its central purpose: external callers cannot bypass application authority.

## Consequences

- HARNS must explicitly implement and verify transition, failure and retry policies.
- Deterministic verification covers verifiable claims; it does not establish the truth of every narrative interpretation.
- Models and frameworks can change behind bounded interfaces.
- Exact providers, review actions and policy parameters remain in open questions; this record does not select them.

## Links / References

- [Harness, evidence verification, MCP and experiment policy](../domains/harness/ai-policy.md)
- [Module ownership and external adapters](../architecture/system.md)
- [Canonical roles and entities](../architecture/domain-model.md)
- [Course alignment](../project/scope.md)
- [Remaining decisions](../project/open-questions.md)
