# HARNS

HARNS is a local financial research workspace for the CSE-481 Engineering Economics
course. It combines deterministic studies and backtests, source-linked reports, controlled
AI interpretation and human review over a fixed 30-stock BIST course cohort.

## Start here

- [Run the desktop app](wiki/domains/desktop/native-launcher.md) for installation and launch commands.
- [Read the course delivery report](wiki/project/course/delivery-report.md) for scenario results, model comparisons and limitations.
- [Download the HARNS model adapter](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA) for local inference with Qwen3.5-4B.
- [Browse the wiki](wiki/README.md) for architecture, development and project status.

## Run locally

From the repository root:

```shell
uv sync --locked
uv run --locked harns smoke
npm --prefix ui ci
npm --prefix ui run build
```

The project pins CPython 3.13.18 and uv 0.13.8. Install the native host dependencies and launch
the app using the [desktop setup](wiki/domains/desktop/native-launcher.md). The CLI and desktop share
the [SQLite workspace](wiki/domains/market-data/sqlite-workspace.md) at `~/Library/Application Support/HARNS`
on macOS. Use an explicit workspace for tests and experiments.

## Project layout

| Path | Responsibility |
| --- | --- |
| [`src/harns/`](src/harns/) | Domain contracts, analytics, application services, provider and storage adapters, CLI and desktop bridge |
| [`ui/`](ui/) | React/TypeScript client, with the native launcher and MCP host under `ui/desktop/` |
| [`experiments/`](experiments/) | Reproduce strategy evaluations, dataset splits, model training, client checks and desktop acceptance |
| [`tests/`](tests/) | Python tests for the core and application contracts |
| [`wiki/`](wiki/) | Technical contracts, course evidence, decisions and session context |

## Research boundaries

Python calculates results and enforces source, cutoff, quality and risk rules. The model
uses bounded tools to interpret their evidence. Reports pin source snapshots and preserve
unknown or blocked outcomes. See [data and provenance](wiki/domains/market-data/provenance.md) and
[AI and harness](wiki/domains/harness/ai-policy.md).

The course requires four scenario reports, five instructor-question acceptance checks,
and a group-trained model evaluated against its unchanged base. The
[course roadmap](wiki/project/roadmap.md#full-course-mvp) owns the delivery scope. HARNS is for
educational research and has no broker order execution.
