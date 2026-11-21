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

## Wiki tree

```text
wiki/
  CLAUDE.md
  README.md
  WIKI-CREATOR.md
  _templates/
    ADR.md
    PAGE.md
  architecture/
    context-map.md
    context-quality.md
    domain-model.md
    file-structure.md
    system.md
  cross-cutting/
    development/
      local-development.md
    ui/
      design-system.md
  decisions/
    ADR-0001-python-modular-monolith-with-inward-dependencies.md
    ADR-0002-provider-independent-canonical-data-contracts.md
    ADR-0003-local-storage-and-immutable-dataset-publication.md
    ADR-0004-separate-scenarios-strategies-and-historical-evaluation.md
    ADR-0005-harns-owned-harness-and-controlled-ai-boundary.md
    ADR-0006-immutable-research-history-and-explicit-replay.md
    ADR-0007-local-desktop-workspaces.md
    ADR-0008-local-first-monorepo.md
    INDEX.md
  domains/
    desktop/
      bridge.md
      frontend.md
      native-launcher.md
      overview.md
    harness/
      ai-policy.md
      local-chat.md
      mcp-client-validation.md
      mcp-tools.md
      model-training-and-evaluation.md
      overview.md
      runtime.md
      scenario-recipes.md
      study-operations.md
      workflow-control.md
    market-data/
      bist-bulletins.md
      context-ingestion.md
      data-dictionary.md
      disclosure-evidence.md
      issuer-metrics.md
      macro-context.md
      overview.md
      provenance.md
      sqlite-workspace.md
    research/
      commands.md
      methodology.md
      overview.md
      report-packages.md
      backtesting/
        engine.md
        portfolio-risk.md
      evaluation/
        market-regimes.md
        statistics.md
        strategy-metrics.md
        strategy-stability.md
      events/
        outcome-rates.md
        technical-analysis.md
        technical-events.md
        technical-indicators.md
        weekday-analysis.md
  project/
    implementation-status.md
    open-questions.md
    product-checklist.md
    roadmap.md
    scope.md
    course/
      cohort-and-index.md
      data-readiness.md
      deterministic-acceptance.md
      overview.md
      question-contracts.md
```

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

- The listed runtime roots exist and the wiki tree matches the checkout.
- Current setup commands refer to the monorepo and use the same source revision.

## Related docs

[Wiki index](../README.md) · [Local development](../cross-cutting/development/local-development.md).

## Last updated

2026-11-20
