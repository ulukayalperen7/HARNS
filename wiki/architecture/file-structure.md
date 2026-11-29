# Repository and wiki layout

## Purpose and scope

Find runtime code, tests, current documentation and local-only material in one checkout.

## Runtime and tests

| Path | Responsibility |
| --- | --- |
| [`src/harns/domain/`](../../src/harns/domain/) | Reference identities, time, prices and strategy contracts |
| [`src/harns/analytics/`](../../src/harns/analytics/) | Deterministic calculations and historical simulations |
| [`src/harns/application/`](../../src/harns/application/) | Use cases, evidence admission, immutable publication, operation recovery and model/tool orchestration |
| [`src/harns/data/`](../../src/harns/data/) | Data capture, decoding and provider adapters |
| [`src/harns/storage/`](../../src/harns/storage/) | SQLite repositories and migrations, local artifact storage |
| [`src/harns/interfaces/`](../../src/harns/interfaces/) | CLI composition and the desktop API |
| [`ui/src/`](../../ui/src/) | React workspace, reusable views and typed bridge |
| [`ui/desktop/`](../../ui/desktop/) | Native launcher, local asset server, MCP transport and packaging |
| [`tests/`](../../tests/), [`ui/tests/`](../../ui/tests/), [`ui/desktop/`](../../ui/desktop/) | Core pytest, frontend unit tests and native host tests |
| [`experiments/`](../../experiments/) | Strategy evaluation, dataset and baseline preparation, model training, MCP clients and end-to-end acceptance |
| [`wiki/`](../README.md) | Technical contracts, course status and accepted ADRs |

## Wiki locations

The [wiki index](../README.md) links the current documentation. Each domain has
an `overview.md` that routes readers to its contracts.

| Location | Contents |
| --- | --- |
| `architecture/` | System boundaries, domain model and repository map |
| `cross-cutting/` | Development and design guidance |
| `decisions/` | ADR index and decision records |
| `domains/` | Market data, research, harness and desktop contracts |
| `project/` | Product scope, current work and open decisions |
| `project/course/` | CSE-481 question contracts, acceptance and evidence |
| `_templates/` | Wiki page and ADR templates |

## Local-only paths

| Location | Contents |
| --- | --- |
| `~/Library/Application Support/HARNS/` | Daily macOS workspace. Treat the SQLite database and referenced artifacts as one backup unit |
| `local_reference/` | Private read-only course material when available |
| `tmp/` | Local research proof workspaces and recovery material. Open only the evidence directly relevant to the task |
| System temporary directory | Reproducible builds, checks and disposable workspaces |
| `.venv/`, `ui/node_modules/`, `ui/desktop/.venv/`, `ui/dist/`, `ui/desktop/dist/` | Reproducible environments or generated builds |

## Rules

- Route market data, research, harness and desktop behavior to their pages under
  `domains/`. Start at the context's `overview.md`.
- Keep system-wide contracts under `architecture/`, shared practices under
  `cross-cutting/`, ADRs under `decisions/` and course delivery under `project/`.
- Use lowercase kebab-case for topic pages and `ADR-NNNN-topic.md` for decisions.
- Use Git history for superseded plans and dated test transcripts. Keep current
  reproducible evidence with the contract or acceptance case it supports.
- Keep the runtime dependency direction and module ownership in
  [architecture](system.md). Use the [technical index](../README.md)
  for subject-specific documentation.
- Check `git worktree list` before moving or removing worktree paths. Keep the daily
  workspace and proof data outside code and documentation reorganizations.

## Source anchors

[CLI](../../src/harns/interfaces/cli.py), [desktop bridge](../../src/harns/interfaces/desktop_api.py),
[native launcher](../../ui/desktop/app.py), [storage guide](../domains/market-data/sqlite-workspace.md)
and [ignore rules](../../.gitignore).

## Verification checklist

- The listed runtime and wiki roots exist and link to the owning entry points.
- Current setup commands refer to the monorepo and use the same source revision.

## Related docs

[Wiki index](../README.md) · [Local development](../cross-cutting/development/local-development.md).

## Last updated

2026-11-29
