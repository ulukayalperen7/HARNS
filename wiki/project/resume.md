# Resume HARNS work

## Purpose and scope

Resume the local course and product work from a single checkpoint. Use the
[checklist](../../docs/PRODUCT_TODO.md) for acceptance criteria and the
[course roadmap](../../docs/ROADMAP.md#full-course-mvp) for submission scope.

## Checkout

Continue in the HARNS checkout on `feature/local-research-completion`. Inspect
`git status --short --branch` and `git log -5 --oneline` before editing.
The latest runtime checkpoint is `2c3a2ff`. The
[macOS verification record](../../docs/archive/development-verification.md#repository-cleanup-verification--2026-11-20)
records the full local test suites, build and isolated startup. Use the
[local verification commands](../../docs/DEVELOPMENT.md#verification-on-macos) for changes.

## Course gates

| Work | Current boundary |
| --- | --- |
| T01–T09 | Local workspace, durable study operations, evidence retrieval, Markets, conversations and controlled catch-up research are in place. |
| T10 | Eleven TUPRS periods have source references and conditional price windows. FY2024 and FY2025 annual leverage checks are documented separately from the stored reaction reports. First-release identity, clock semantics and interim TTM coverage remain open. [Issuer evidence](../../docs/ISSUER_METRICS.md#official-presentation-availability-acquisition-inventory) |
| T11 | EREGL/FX replay and BIST bulletin diagnostics exist. Strict pricing and approved context still need compatible historical inputs and evidence of availability. [Macro context](../../docs/MACRO_CONTEXT.md) · [Bulletin audit](../../docs/BIST_BULLETIN.md) |
| T12 | Some evidence, authenticated FX review and replay are available. Broader memory and evidence policies, Strategy E, statistical comparisons and integrated order-level risk remain open. [T12 criteria](../../docs/PRODUCT_TODO.md#t12--evidence-verification-review-memory-and-remaining-evaluation) |
| T13–T16 | Freeze model data and evaluation splits, measure the base model, fine-tune locally, complete client checks, run the five app acceptance cases and prepare the offline Mac delivery. [Model protocol](../../docs/MODEL_TRAINING_AND_EVALUATION.md) · [MCP client evidence](../../docs/MCP_CLIENT_VALIDATION.md) |

## Recommended next task

Rehearse the five [instructor questions](../../docs/COURSE_QUESTION_CONTRACTS.md)
through the native app on an isolated copy with pinned inputs. Start with scripted
requests. The [deterministic rehearsal](../../docs/DETERMINISTIC_ACCEPTANCE.md#five-question-rehearsal)
already reproduced ten retained reports, with a strict and descriptive case per question.
The app rehearsal should record separately the strict source block, conditional result,
actual run and source references, and any missing app capability. Use those results to
choose the next T12 gap and define held-out cases for T13.

Product changes remain listed in the [product backlog](../../docs/PRODUCT_TODO.md#post-course-product-backlog--retained-not-silently-required-now).
The current app supports source-backed screening and descriptive valuation of a holding
against an explicitly selected retained close. [Desktop capabilities](../../docs/DESKTOP_APP.md)

## Rules and verification checklist

- Verify the branch, checkout and exact source IDs before running a rehearsal.
- Use local Mac checks with isolated SQLite workspaces. Keep local datasets, worktrees
  and artifacts intact during routine repository work.
- Keep strict outcomes, descriptive results and model evaluation distinct in the record.
- Put new durable status in the [product checklist](../../docs/PRODUCT_TODO.md).

## Source anchors and related docs

[Wiki index](../README.md) · [Repository layout](../architecture/file-structure.md)
· [Implementation inventory](../../docs/IMPLEMENTATION_STATUS.md).

## Last updated

2026-11-20
