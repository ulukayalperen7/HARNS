# Resume HARNS work

## Purpose and scope

Resume the local course and product work from a single checkpoint. Use the
[checklist](product-checklist.md) for acceptance criteria and the
[course roadmap](roadmap.md#full-course-mvp) for submission scope.

## Checkout

Continue in the HARNS checkout on local `main`. Inspect
`git status --short --branch` and `git log -5 --oneline` before editing.
Runtime checkpoint `2c3a2ff` passed 2,412 Python, 74 frontend and 14 native-host tests
on macOS arm64, alongside the production build and isolated startup. Use the
[local verification commands](../cross-cutting/development/local-development.md#verification-on-macos) for changes.

## Course gates

| Work | Current boundary |
| --- | --- |
| T01–T09 | Local workspace, durable study operations, evidence retrieval, Markets, conversations and controlled catch-up research are in place. |
| T10 | Eleven TUPRS periods have source references and conditional price windows. FY2024 and FY2025 annual leverage checks are documented separately from the stored reaction reports. First-release identity, clock semantics and interim TTM coverage remain open. [Issuer evidence](../domains/market-data/issuer-metrics.md#official-presentation-availability-acquisition-inventory) |
| T11 | EREGL/FX replay and BIST bulletin diagnostics exist. Strict pricing and approved context still need compatible historical inputs and evidence of availability. [Macro context](../domains/market-data/macro-context.md) · [Bulletin audit](../domains/market-data/bist-bulletins.md) |
| T12 | Some evidence, authenticated FX review and replay are available. Broader memory and evidence policies, Strategy E, statistical comparisons and integrated order-level risk remain open. [T12 criteria](product-checklist.md#t12--evidence-verification-review-memory-and-remaining-evaluation) |
| T13–T16 | Freeze model data and evaluation splits, measure the base model, fine-tune locally, complete client checks, run the five app acceptance cases and prepare the offline Mac delivery. [Model protocol](../domains/harness/model-training-and-evaluation.md) · [MCP client evidence](../domains/harness/mcp-client-validation.md) |

## Recommended next task

Rehearse the five [instructor questions](course/question-contracts.md)
through the native app on an isolated copy with pinned inputs. Start with scripted
requests. The [deterministic rehearsal](course/deterministic-acceptance.md#five-question-rehearsal)
already reproduced ten retained reports, with a strict and descriptive case per question.
The app rehearsal should record separately the strict source block, conditional result,
actual run and source references, and any missing app capability. Use those results to
choose the next T12 gap and define held-out cases for T13.

Product changes remain listed in the [product backlog](product-checklist.md#post-course-product-backlog--retained-not-silently-required-now).
The current app supports source-backed screening and descriptive valuation of a holding
against an explicitly selected retained close. [Desktop capabilities](../domains/desktop/bridge.md)

## Rules and verification checklist

- Verify the branch, checkout and exact source IDs before running a rehearsal.
- Use local Mac checks with isolated SQLite workspaces. Keep local datasets, worktrees
  and artifacts intact during routine repository work.
- Keep strict outcomes, descriptive results and model evaluation distinct in the record.
- Put new durable status in the [product checklist](product-checklist.md).

## Source anchors and related docs

[Wiki index](../README.md) · [Repository layout](../architecture/file-structure.md)
· [Implementation inventory](implementation-status.md).

## Last updated

2026-11-20
