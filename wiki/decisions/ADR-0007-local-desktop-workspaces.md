# ADR 0007 — Local desktop workspaces

**Status:** Superseded by [ADR 0008](ADR-0008-local-first-monorepo.md)

**Decision date:** 2026-11-20

## Context

The user requires a downloadable desktop application with no separately configured
database service and chooses SQLite for device-local research records. A React/TypeScript
interface exists at the separate HARNS-UI project. Financial authority and calculations
remain in the Python application services.

## Decision

Use SQLite as the desktop workspace metadata store, through the same research and
lifecycle ports as the shared PostgreSQL adapter. Store permitted source/report/Parquet
artifacts in the local private artifact directory, with exact content-addressed references.
The shared PostgreSQL profile in ADR0003 remains available for collaboration; a local
workspace is independent and does not automatically synchronize records across devices.

Use short atomic transactions, foreign keys, immutable publication/journal guards,
stable attempt identities and coherent history reads. WAL mode requires a runtime with
the upstream WAL-reset correction. Preserve existing financial rules and report bytes.
Read operations must not initialize an absent database.

Keep the existing React interface for the desktop presentation. A Python webview shell
and bounded application bridge are the desktop integration direction; QML is not required
to preserve the existing interface. The bridge must not expose shell, arbitrary SQL,
policy mutation or client-supplied authority. The packaged runtime and data/model handling
must be verified independently; a storage adapter alone is not a desktop release.

## Consequences

SQLite serializes writers; calculations execute outside short metadata transactions.
Same-host local storage is required, with artifacts and database backed up consistently.
Performance must be measured on actual workloads, not inferred from the database choice.
Native installers and local-model integration remain separate deliverables.

## References

- [Shared profile and immutable publication](ADR-0003-local-storage-and-immutable-dataset-publication.md)
- [SQLite application uses](https://www.sqlite.org/whentouse.html)
- [SQLite WAL and corrected runtimes](https://www.sqlite.org/wal.html)
- [Python webview application boundary](https://pywebview.flowrl.com/guide/architecture.html)
