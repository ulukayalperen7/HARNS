# HARNS context map

## Purpose and scope

Identify who owns a decision, which interface carries the result and where to verify
it. These are documentation and application boundaries inside the HARNS monorepo.

```mermaid
flowchart LR
    Desktop["Desktop and CLI"] --> Harness["Harness"]
    Client["External MCP client"] --> Harness
    Harness --> Research["Deterministic research"]
    Harness --> Data["Market data and snapshots"]
    Research --> Data
    Harness --> Model["Local model adapter"]
```

| Boundary | Contract |
| --- | --- |
| [Market data](../domains/market-data/overview.md) | Captures inputs, verifies source and time properties, and publishes immutable snapshots. |
| [Research](../domains/research/overview.md) | Accepts pinned inputs and returns measurements, quality limits and reproducible report references. |
| [Harness](../domains/harness/overview.md) | Controls tool scope, durable operations, claim verification, and allowed review and replay. |
| [Desktop](../domains/desktop/overview.md) | Requests application actions and renders authoritative result and lifecycle metadata. |

## Rules

Source retrieval, deterministic calculation, model interpretation and human review use
separate contracts. A model or UI cannot grant stricter source eligibility or replace an
immutable result. See [system architecture](system.md) and the [authority decision](../decisions/ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md).

## Source anchors

[CLI](../../src/harns/interfaces/cli.py) · [desktop API](../../src/harns/interfaces/desktop_api.py)
· [application services](../../src/harns/application/) · [analytics](../../src/harns/analytics/)
· [source adapters](../../src/harns/data/) · [storage](../../src/harns/storage/)

## Verification checklist

- A new action reaches the application handler through its approved interface.
- Reports pin the inputs and preserve quality and eligibility status.
- The source and dependency direction match the owning documentation.

## Related docs

[Repository layout](file-structure.md) · [Domain model](domain-model.md)

## Last updated

2026-11-20
