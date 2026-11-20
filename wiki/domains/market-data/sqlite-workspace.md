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

Ordered migration2 adds immutable study-operation bindings and dispatch/cancel signals.
Migration1 bytes and checksum remain pinned. Existing databases upgrade atomically;
unknown, missing or changed migration prefixes are rejected. See
[operation recovery](../harness/study-operations.md) for the operation contract.

Migration 3 adds saved conversation, selection, turn and model preference records.
Conversation metadata and completed answer text live in `harns.sqlite`. Chat links to existing source, study
operation and report identities. The separate local `harns.chat.lock` database coordinates
active inference and contains no transcript records. Workspace backups use the main
SQLite database and its artifacts. See [local chat](../harness/local-chat.md) for turn and retention
behavior.

Migration 4 extends the durable operation kind constraint to catch-up. The
transaction preserves existing operation and signal rows, chat origins, ordering
indexes, foreign keys and immutability triggers. Schema files for migrations 1–3
keep their pinned bytes and checksums.

Migration 5 admits disclosure reaction operations and indexes explicitly added KAP
evidence references in `desktop_disclosure_inputs`. The artifact store retains the
original HTML and parsed evidence. The transaction preserves existing operations,
signals, chat origins and migration 1–4 checksums.

Migration 6 admits FX-stock operations and indexes verified local macro/context references
by kind and cutoff in `research_context_catalog`. Claims and original source objects remain
in the artifact store. Migration 1–5 checksums are preserved.

Migration 7 adds an immutable evidence reference keyed by lifecycle run and registered
policy revision. SQLite records its first selection time. The typed bundle and its
exact provenance live in the artifact store. Re-registering the same evidence preserves
the first timestamp. A different reference for the same binding conflicts.

Migration 8 adds immutable interpretation reservations keyed by attempt ID and
bound to a committed evidence policy revision. A separate immutable row records
the outcome. The artifact store preserves the request, raw response when
available and outcome manifest. A reservation prevents duplicate generation for
the same ID while the model runs outside the write transaction. Replay reads the
retained artifacts and does not require an active runtime.

Migration 9 appends authenticated study review records. Each record binds the
verified interpretation result and the previous review in the same run. SQLite
checks the prior review inside the write transaction and preserves each review
when a later one supersedes it.

Migration 10 adds the workspace watchlist. A toggle saves or removes one
BIST cohort symbol in a short transaction. The watchlist is included in the
same SQLite backup as the workspace.

Migration 11 adds named Markets filters. Each stores the directory query and
the saved-prices and watchlist toggles. Up to 20 filters can be saved per workspace.

## Desktop presentation

The React/TypeScript interface and native launcher live under `ui/`. Python owns the
financial services and SQLite. The [native desktop application](../desktop/bridge.md)
exposes bounded financial services and durable operation recovery. The desktop document
owns the current verified interface, local-model and distribution capabilities and limits.

## Performance

Financial calculations execute outside metadata write transactions. The local adapter
does not impose a network round trip, but serializes simultaneous writers. Workload,
artifact I/O and calculation cost determine observed speed; no universal speedup is
claimed. Measure actual origination/reproduction with identical retained inputs and
separate it from UI responsiveness or future model inference.

See [ADR 0008](../../decisions/ADR-0008-local-first-monorepo.md),
[SQLite application uses](https://www.sqlite.org/whentouse.html) and
[WAL behavior and corrected runtimes](https://www.sqlite.org/wal.html).

## Manual research portfolio

The desktop Portfolio view stores dated manual lots in each SQLite workspace. It
accepts instruments from the declared BIST study catalog, a positive exact share
quantity, an ISO acquisition date, and an optional nonnegative TRY unit cost per
share. Decimal strings preserve up to 18 integer and 12 fractional digits. Missing
cost stays unknown; no price, valuation, performance or broker position is inferred.

Migration 12 adds `research_holdings` without changing prior migration checksums.
Holding UUIDs make unchanged save retries idempotent; conflicting payloads are
rejected. Removed IDs remain tombstoned so a delayed retry cannot restore a removed
lot. The active portfolio is limited to 500 lots. This mutable local workspace view
is separate from immutable historical research records and is included in database
backups.
