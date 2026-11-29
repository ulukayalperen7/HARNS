# Local desktop storage

SQLite stores research metadata for the local desktop and CLI. Immutable captures,
Parquet and reports live in the workspace artifact directory. Both entry points use
the platform-local HARNS workspace by default.

Use an explicit file to isolate CLI research:

```sh
harns --database /private/workspace/harns.sqlite storage-init
harns --database /private/workspace/harns.sqlite analyze-weekday \
  --snapshot SNAPSHOT_UUID --start 2024-01-01 --split 2026-01-01 \
  --as-of 2026-09-10 --per-side-cost-bps 12.5 --descriptive \
  --attempt-id REQUEST_UUID --artifacts /private/workspace/artifacts \
  --output /private/workspace/report.html
```

Create the parent folder before initializing an explicit file. `storage-init` creates
the default workspace directory when needed. Reading an absent database leaves it absent.
`--database` selects the file for capture, research and history commands. The
default artifact directory sits beside that file. Use `--artifacts` for a separate
directory that holds the referenced files.

## Transaction and integrity boundaries

Each operation owns a connection. Short write transactions acquire SQLite's write lock
before checking attempt/header state; reads use a consistent database snapshot. Foreign
keys and full synchronous durability are enabled. A financial result and its input
relations commit together; a lifecycle event and its updated header also commit together.
Five-second lock waits bound contention; unresolved storage contention is an explicit
operational error and leaves retry behavior to the owning application operation.

Published snapshots/results/input relations and lifecycle events have immutable guards.
Lifecycle headers can advance only with the matching event and pinned identity; terminal
headers cannot change. Existing fingerprints, attempt conflicts and event validation
remain authoritative. Direct database administration is trusted and is not a substitute
for an authenticated external-client boundary.

WAL enables same-host readers and a serialized writer. The runtime requires the upstream
WAL-reset correction: SQLite3.51.3+, or the3.50.7/3.44.6 corrected release branches.
Schema initialization is transactional and checksum pinned. Network filesystem workspaces
are outside this profile; keep the database, WAL state and referenced artifacts together
when backing up. Use SQLite backup mechanisms rather than copying a live database alone.

## Workspace records

The [migration runner](../../../src/harns/storage/sqlite_connection.py) checks the
ordered version and digest prefix before applying outstanding schema changes in a
transaction. A missing, altered or unknown migration fails verification.

- Study operation bindings and dispatch/cancel signals share the workspace with
  saved chat turns and their operation links. A separate `harns.chat.lock`
  coordinates inference. [Operation recovery](../harness/study-operations.md) · [Chat retention](../harness/local-chat.md)
- SQLite indexes disclosure inputs and macro/context references. Financial documents
  and typed evidence stay in content-addressed artifacts. Selecting the same evidence
  for a run and policy preserves its first selection time. A different binding conflicts.
- An interpretation reservation binds the attempt to its evidence. The result is
  appended after inference, outside the write transaction. An authenticated review
  pins that result and the preceding review. [Evidence, review and replay](../harness/ai-policy.md)
- Watchlist entries, saved market filters and research holdings are mutable workspace
  records. They are included in the same database backup.

## Backup and restore

Stop writers and supply the quiescent workspace and a new output directory outside it.

```sh
uv run --locked python experiments/acceptance/restore.py PRIVATE_WORKSPACE NEW_DIRECTORY
```

The [restore runner](../../../experiments/acceptance/restore.py) uses SQLite's backup API,
copies the artifact directory and creates a separate restored workspace. It checks
database integrity, foreign keys and each restored file's SHA-256 against its name.

## Manual research portfolio

The desktop Portfolio view stores dated manual lots in each SQLite workspace. It
accepts instruments from the declared BIST study catalog, a positive exact share
quantity, an ISO acquisition date, and an optional nonnegative TRY unit cost per
share. Decimal strings preserve up to 18 integer and 12 fractional digits. Missing
cost stays unknown; no price, valuation, performance or broker position is inferred.

`research_holdings` stores the lots.
Holding UUIDs make unchanged save retries idempotent; conflicting payloads are
rejected. Removed IDs remain tombstoned so a delayed retry cannot restore a removed
lot. The active portfolio is limited to 500 lots. This mutable local workspace view
is separate from immutable historical research records and is included in database
backups.
