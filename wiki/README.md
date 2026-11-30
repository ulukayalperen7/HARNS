# HARNS wiki

HARNS runs reproducible BIST research in a local desktop workspace. Python calculates
the results and checks evidence. Pinned study models can explain bounded results. The CSE-481
course profile supplies a fixed cohort, study questions and evaluation cases.

## Start here

| Need | Page |
| --- | --- |
| Run, develop or test HARNS | [Local development](cross-cutting/development/local-development.md) |
| See what the app supports | [Implementation status](project/implementation-status.md) |
| Prepare CSE-481 hand-in or live demo | [Course acceptance](project/course/overview.md) |
| Pick up product work | [Product checklist](project/product-checklist.md) |
| Find code or tests | [Repository map](architecture/file-structure.md) |

## Technical contracts

| Context | Owns |
| --- | --- |
| [Market data](domains/market-data/overview.md) | Sources, identity, calendar, provenance and SQLite storage |
| [Research](domains/research/overview.md) | Deterministic studies, backtests, evaluation and reports |
| [Harness](domains/harness/overview.md) | Controlled tools, models, evidence, review and replay |
| [Desktop](domains/desktop/overview.md) | React workspace, bridge, native host and packaging |

[System architecture](architecture/system.md) · [Context map](architecture/context-map.md) ·
[Domain model](architecture/domain-model.md) · [Accepted decisions](decisions/INDEX.md) ·
[Design system](cross-cutting/ui/design-system.md)

## Project and maintenance

[Scope](project/scope.md) · [Roadmap](project/roadmap.md) · [Open decisions](project/open-questions.md)

[Repository instructions](../AGENTS.md) · [Context quality](architecture/context-quality.md) ·
[Wiki authoring](WIKI-CREATOR.md)
