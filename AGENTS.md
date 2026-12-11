# HARNS — Agent Instructions

Use the user's preferred language for conversation and English for code, comments,
documentation and commits.

## Context

Start at the [wiki index](wiki/README.md). Read the owning contract, relevant
[accepted ADRs](wiki/decisions/INDEX.md) and source for the task. Use the
[repository map](wiki/architecture/file-structure.md) to find entry points and tests.
Keep factual claims and verification evidence at their [document owner](wiki/architecture/context-quality.md).

## Engineering boundaries

- Keep the Python core, React UI and native launcher in one repository. Preserve their established module boundaries.
- Python owns deterministic financial calculations and evidence admission. Use validated provider adapters with explicit provenance and controlled fallback.
- Keep instrument selections and research and model profiles explicit. General calculations accept versioned selections and research parameters.
- Keep current market state separate from immutable research snapshots, results, decisions and evidence.
- Use inference for requested interpretation or reasoning. Keep model training independent of core development.
- Keep SQLite workspaces, private references under `local_reference/`, credentials,
  datasets, model weights and generated artifacts outside Git.

## Workflow

- Inspect the branch and worktree before editing. Follow the
  [Git workflow](wiki/cross-cutting/development/local-development.md#git-and-collaboration)
  and the user's authorization for branch, commit and push operations.
- Keep edits within scope and preserve contributor changes. Consult accepted ADRs before changing architecture.
- Verify with the [local development guide](wiki/cross-cutting/development/local-development.md)
  and isolated workspaces. Update the owning contract when behavior changes.
- Report what changed, technical decisions, executed checks, remaining limits and Git status in the conversation.
