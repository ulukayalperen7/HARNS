# ADR 0008 — Local-first monorepo

**Status:** Accepted

**Decision date:** 2026-11-20

## Context

HARNS runs on one computer. The desktop and CLI need to reference the same research
workspace, and the React client, desktop launcher and Python bridge need a shared release
revision.

## Decision

Use SQLite for metadata, manifests, research runs, lifecycle events and durable operations.
Keep immutable captures, Parquet and reports in the workspace artifact directory. The CLI
and desktop use the platform-local HARNS workspace by default, with explicit paths for
isolated workspaces. Backups must include both the database and its referenced artifacts.

Keep the existing SQLite schema migration bytes and identifiers. Put the React client and
native launcher under `ui/` in the HARNS repository. Python continues to own calculations,
source admission and workflow policy. Publish only code and application resources in Git.

This supersedes [ADR 0003](ADR-0003-local-storage-and-immutable-dataset-publication.md) and
[ADR 0007](ADR-0007-local-desktop-workspaces.md). [ADR 0006](ADR-0006-immutable-research-history-and-explicit-replay.md)
continues to define research history and replay guarantees.

## Alternatives considered

- A separately deployed database would add service operations and credentials for a
  single-computer workspace.
- A separately versioned UI would require release tooling to pair commits and test their
  bridge contract.

## Consequences

SQLite serializes writers. Financial work stays outside short metadata write transactions.
Each workspace is local to one host. Two devices can exchange explicit exports and backups.
The monorepo lets the Mac build the UI and exercise the desktop bridge from the same
checkout as the core. See [local verification](../cross-cutting/development/local-development.md#verification-on-macos).
