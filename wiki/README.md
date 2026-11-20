# HARNS wiki

HARNS is a local financial research workspace for the CSE-481 BIST study cohort.
The wiki owns the project context, technical contracts and decisions. Code and tests
verify implemented behavior.

## Where to start

1. [Repository instructions](../AGENTS.md) and [session rules](CLAUDE.md).
2. [Product checklist](project/product-checklist.md) for work and acceptance criteria.
3. [Context map](architecture/context-map.md) and [repository layout](architecture/file-structure.md)
   to find the owning domain and its source.
4. [Local development](cross-cutting/development/local-development.md) for Mac setup and checks.

## Bounded contexts

| Context | Owns |
| --- | --- |
| [Market data](domains/market-data/overview.md) | Sources, identity, calendar, provenance, publication and workspace storage |
| [Research](domains/research/overview.md) | Deterministic scenarios, event studies, strategy backtests, evaluation and retained reports |
| [Harness](domains/harness/overview.md) | Controlled tools, local models, evidence, operations, review and replay |
| [Desktop](domains/desktop/overview.md) | Research workspace UI, typed bridge, native host and packaging |

## Architecture and cross-cutting patterns

- [System architecture](architecture/system.md) and [domain model](architecture/domain-model.md)
- [Design system](cross-cutting/ui/design-system.md) and [local development](cross-cutting/development/local-development.md)
- [Architecture decisions](decisions/INDEX.md)

## Project and course

- [Scope](project/scope.md), [roadmap](project/roadmap.md), [product checklist](project/product-checklist.md),
  [implementation status](project/implementation-status.md) and [open questions](project/open-questions.md)
- [Course acceptance](project/course/overview.md) — study cohort, source readiness, question contracts and rehearsal evidence

## Wiki maintenance

- [Context quality](architecture/context-quality.md) sets the page standard.
- [Wiki authoring](WIKI-CREATOR.md) defines where to add and maintain information.
- [Page template](_templates/PAGE.md) and [ADR template](_templates/ADR.md) are available for new material.

## Last updated

2026-11-20
