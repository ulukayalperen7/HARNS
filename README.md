# HARNS

HARNS is a local financial research workspace for the CSE-481 Engineering Economics
course. It combines deterministic studies and backtests, source-linked reports, controlled
AI interpretation and human review over a fixed 30-stock BIST course cohort.

**Start here**

- [Wiki and session entry point](wiki/README.md) — project map, documentation ownership and where to resume.
- [Current work and open gates](wiki/project/resume.md) — course readiness and the next task.
- [Local development](docs/DEVELOPMENT.md) — Mac setup, verification and packaging.
- [Technical documentation](docs/README.md) — research contracts, architecture, course requirements and ADRs.

## Run locally

From the repository root:

```shell
uv sync --locked
uv run --locked harns smoke
npm --prefix ui ci
npm --prefix ui run build
```

The project pins CPython 3.13.18 and uv 0.13.8. Install the native host dependencies and launch
the app using the [desktop setup](ui/desktop/README.md). The CLI and desktop share
the [SQLite workspace](docs/SQLITE_STORAGE.md) at `~/Library/Application Support/HARNS`
on macOS. Use an explicit workspace for tests and experiments.

## Project layout

| Path | Responsibility |
| --- | --- |
| [`src/harns/`](src/harns/) | Domain contracts, analytics, application services, provider and storage adapters, CLI and desktop bridge |
| [`ui/`](ui/) | React/TypeScript client, with the native launcher and MCP host under `ui/desktop/` |
| [`tests/`](tests/) | Python tests for the core and application contracts |
| [`docs/`](docs/) | Owning technical contracts, acceptance evidence, course scope and architectural decisions |
| [`wiki/`](wiki/) | Repository map and current session context |

## Research boundaries

Python calculates results and enforces source, cutoff, quality and risk rules. The model
uses bounded tools to interpret their evidence. Reports pin source snapshots and preserve
unknown or blocked outcomes. See [data and provenance](docs/DATA_AND_PROVENANCE.md) and
[AI and harness](docs/AI_AND_HARNESS.md).

The course requires four scenario reports, five instructor-question acceptance checks,
and a group-trained model evaluated against its unchanged base. The
[course roadmap](docs/ROADMAP.md#full-course-mvp) owns the delivery scope. HARNS is for
educational research and has no broker order execution.
