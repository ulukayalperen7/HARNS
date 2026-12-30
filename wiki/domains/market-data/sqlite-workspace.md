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

Before SQLite commits metadata that references an artifact, the
[artifact store](../../../src/harns/storage/artifacts.py) writes the payload to a
temporary file in the artifact directory, flushes it and calls `fsync` on the file.
It publishes the SHA-256 name with an exclusive hard link, preserving any existing
file at that name. On POSIX it then calls `fsync` on the directory. It reopens the
digest path and verifies the size and SHA-256 even when the file already existed,
then removes the temporary file.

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
- Interpretation uses two write transactions. `reserve` commits the attempt and its
  evidence-bound request. Inference runs outside both transactions, then `finish`
  appends the result reference in the second transaction. A crash between commits
  leaves a readable reservation with `state` set to `unresolved` and `result` set to
  `null`. An authenticated review pins the verified result and the preceding review.
  [Interpretation storage](../../../src/harns/storage/sqlite_study_interpretations.py) ·
  [Interpretation service](../../../src/harns/application/study_interpretation.py) ·
  [Evidence, review and replay](../harness/ai-policy.md)
- Watchlist entries, saved market filters and research holdings are mutable workspace
  records. They are included in the same database backup.
- Migration 15 adds `market_listings` and `market_registry_sync`. Unique venue/ticker,
  venue/ISIN and FIGI constraints protect the current projection. An exchange update
  applies in one write transaction. The update source, effective dates, last successful
  synchronization and source digest remain queryable. Verified input exports use the
  existing artifact directory. Earlier tickers stay attached to their listing to preserve
  saved captures, watchlists and portfolio lots.
- Daily prices use indexed snapshot identities, symbols and capture times in SQLite.
  The immutable raw capture and compressed Parquet observations stay in the artifact
  store. Exact bytes are content-addressed, so repeat deliveries reuse files where
  digests match. This keeps a second OHLCV copy out of SQLite. Existing and new
  manifests carry their pinned calendar edition, basis, units and source details.
  Published evidence survives cache expiry and data refresh. Workspace backup and
  restore includes all registry references and price vintages. Only future cache
  projections may be rebuilt or evicted independently of retained research evidence.

## Backup and restore

Stop writers and stage a consistent SQLite backup as `PRIVATE_WORKSPACE/harns.sqlite`
in a fresh directory. The CLI selects its artifact root per invocation. While writers
are stopped, copy the files from every root used with this database into
`PRIVATE_WORKSPACE/artifacts/`, including the default `artifacts/` beside the database
and any custom `--artifacts` roots used. Choose a new output directory outside the
staged workspace. [CLI artifact path](../../../src/harns/interfaces/research.py)

```sh
uv run --locked python experiments/acceptance/restore.py PRIVATE_WORKSPACE NEW_DIRECTORY
```

The [restore runner](../../../experiments/acceptance/restore.py) uses SQLite's backup API,
copies only the adjacent `artifacts/` directory and creates `NEW_DIRECTORY/restored/`.
It checks database integrity, foreign keys and the SHA-256 of each file present.
Before accepting the backup, verify that every artifact digest referenced by
`restored/harns.sqlite` resolves to a file with that SHA-256 in `restored/artifacts/`.
The following command reopens one retained financial report from that copy.

```sh
harns --database NEW_DIRECTORY/restored/harns.sqlite replay FINANCIAL_RUN_UUID \
  --artifacts NEW_DIRECTORY/restored/artifacts
```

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
