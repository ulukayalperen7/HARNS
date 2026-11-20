# ADR 0001 — Python Modular Monolith with Inward Dependencies

**Status:** Accepted

**Decision date:** 2026-10-21

## Context

HARNS starts as a local course research system with a longer-term personal research scope. Data acquisition, financial calculations, research and AI need clear responsibilities without independent service deployment. The modular monolith is a HARNS design decision, not an instructor-mandated deployment architecture.

## Decision

Use a Python modular monolith: one repository and one application boundary initially, with explicit internal module ownership and inward source dependencies.

Core/domain contracts must not depend on providers, persistence, UI, MCP, LLM SDKs or other infrastructure. Infrastructure adapters implement contracts owned by the inner consuming layers; application composition connects those implementations. Generic analytics must not fetch through providers or scenarios arbitrarily.

The conceptual architecture describes responsibilities, not a requirement to create every module or directory at the outset. Introduce only the boundaries needed by the approved implementation slice. This decision does not imply a future move to microservices.

## Alternatives Considered

- Notebook/script-centered organization: useful for exploration, but insufficient as the sole owner of reusable research and control logic.
- Provider- or framework-centered organization: convenient integration at the cost of coupling core behavior to external implementations.
- Independently deployed services: additional operational boundaries without a current requirement.

## Rationale

A single application keeps deployment and local integration simple while explicit dependency rules preserve replaceability and understandable responsibilities. These are design trade-offs, not results of implementation benchmarks.

## Consequences

- Module isolation requires disciplined interfaces and review rather than separate processes.
- Provider, storage and interface changes should remain behind their contracts.
- A large initial folder tree or abstraction framework is not required.
- Independent scaling and deployment are not current goals.

## Links / References

- [Architecture: module ownership and dependency direction](../architecture/system.md)
- [Vision and scope](../project/scope.md)
- [Development and review discipline](../cross-cutting/development/local-development.md)
