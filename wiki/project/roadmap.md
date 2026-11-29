# HARNS — Roadmap

This page owns product sequencing. The [scope](scope.md) defines requirements,
the [product checklist](product-checklist.md) tracks open product work and the
[course acceptance page](course/overview.md) tracks live evaluation and hand-in.
Use the [accepted ADRs](../decisions/INDEX.md) for architecture decisions.

## Local Course LLM Track

The [training record](../domains/harness/model-training-and-evaluation.md) contains the
frozen dataset, base evaluation, QLoRA adapter and offline Mac probes. Use the pinned
runtime and fresh questions to measure genuine MCP selection, correct arguments and
checked explanations. Keep model tuning independent of deterministic research.

## First Vertical Slice

The [retained catch-up study](course/deterministic-acceptance.md) exercises the
price-and-sector baseline from pinned inputs to an inspectable report. Expanded
studies rely on the same [source admission and replay](../domains/market-data/provenance.md)
contracts.

## Course MVP Expansion

1. Establish historical eligibility for the retained prices, benchmarks, issuer
   releases, macro observations and approved claims needed by the target study.
2. Reproduce scenario outcomes and parameterized strategy ledgers with explicit
   costs, exclusions, risk and benchmark assumptions.
3. Exercise the trained adapter, real MCP service, evidence checks and human review
   together on the disconnected presentation computer.

See the [course acceptance checklist](course/overview.md) for evidence and prerequisites.

## Full Course MVP

The [course source register](scope.md#course-reference-alignment) and
[§36 deliverable review](course/brief-review.md) define the course scope. Complete
the [acceptance checklist](course/overview.md#delivery-and-demo-checklist) and
record exclusions and source limitations in the delivery evidence.

## Post-Course Capability Backlog

This is an unordered capability backlog. Start a capability only when usage and data access justify it; do not prebuild its infrastructure.

| Capability area | Possibilities |
|---|---|
| Broader research coverage | Wider BIST coverage/history; U.S. equities such as NVDA/AAPL; crypto; FX; gold/commodities; ETFs/funds |
| Personal research workspace | Saved financial screens and richer comparison views |
| Ongoing research | Scheduled research, alerts, automated approved-channel YouTube/video discovery and lawful transcript processing, source-aware RAG, richer context ingestion and outcome/postmortem journal |
| Personal finance context | Portfolio tracking, accounting, exposure and rebalancing analysis; manual/imported transactions or read-only account synchronization |
| Simulation | Paper trading after explicit account/simulation boundaries are understood |
| Optional analytics | ML ranking/regime/probability models evaluated against deterministic baselines |
| Delivery/runtime | Optional centralized HARNS API/UI, additional model adapters (GPT/Claude for personal use), background processing or an agent runtime only when concrete needs justify them |

Market additions supply providers, mappings, capabilities and market policies. Portfolio/account state stays outside research/backtest state. Real execution has no current implementation plan and requires a separate deliberate scope/security decision.

Hosted collaboration remains a separate product decision.
