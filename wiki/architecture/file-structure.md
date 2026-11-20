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
| [`docs/`](../../docs/README.md) | Technical contracts, course status and accepted ADRs |
| [`docs/archive/`](../../docs/archive/README.md) | Dated verification records |

## Wiki tree

```text
wiki/
  README.md
  CLAUDE.md
  WIKI-CREATOR.md
  _templates/
    ADR.md
    PAGE.md
  architecture/
    context-quality.md
    file-structure.md
  project/
    resume.md
```

## Local-only paths

| Location | Contents |
| --- | --- |
| `~/Library/Application Support/HARNS/` | Daily macOS workspace. Treat the SQLite database and referenced artifacts as one backup unit |
| `local_reference/` | Private read-only course material when available |
| `tmp/` and separate worktrees | Isolated proofs, test workspaces, build experiments and work in progress |
| `.venv/`, `ui/node_modules/`, `ui/desktop/.venv/`, `ui/dist/`, `ui/desktop/dist/` | Reproducible environments or generated builds |

## Rules

- Keep the runtime dependency direction and module ownership in
  [architecture](../../docs/ARCHITECTURE.md). Use the [technical index](../../docs/README.md)
  for subject-specific documentation.
- Check `git worktree list` before moving or removing worktree paths. Keep the daily
  workspace and proof data outside code and documentation reorganizations.

## Source anchors

[CLI](../../src/harns/interfaces/cli.py), [desktop bridge](../../src/harns/interfaces/desktop_api.py),
[native launcher](../../ui/desktop/app.py), [storage guide](../../docs/SQLITE_STORAGE.md)
and [ignore rules](../../.gitignore).

## Verification checklist

- The listed runtime roots exist and the wiki tree matches the checkout.
- Current setup commands refer to the monorepo and use the same source revision.

## Related docs

[Wiki index](../README.md) · [Local development](../../docs/DEVELOPMENT.md).

## Last updated

2026-11-20
