# Local desktop storage

SQLite is the default storage direction for a device-local desktop workspace. It uses
the same immutable snapshot/result and lifecycle ports as the shared PostgreSQL profile.
Financial calculations, artifacts and report contracts remain independent of the backend.

The CLI selects a local file explicitly:

```sh
harns --database /private/workspace/harns.sqlite storage-init
harns --database /private/workspace/harns.sqlite analyze-weekday \
  --snapshot SNAPSHOT_UUID --start 2024-01-01 --split 2026-01-01 \
  --as-of 2026-09-10 --per-side-cost-bps 12.5 --descriptive \
  --attempt-id REQUEST_UUID --artifacts /private/workspace/artifacts \
  --output /private/workspace/report.html
```

The parent folder must exist. Initialization is explicit; reading an absent database
does not create it. `--database` overrides the PostgreSQL environment selection. The
same selection supports capture/publication, deterministic research and controlled
review/history commands. Existing PostgreSQL workspaces are not automatically copied
or synchronized into the local file.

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
[operation recovery](STUDY_OPERATIONS.md) for the shared SQLite/PostgreSQL contract.

## Desktop presentation

The existing React/TypeScript interface is kept in the separate HARNS-UI project. Python
owns financial services and SQLite. The [native desktop application](DESKTOP_APP.md)
exposes bounded financial services and durable operation recovery. The desktop document
owns the current verified interface, local-model and distribution capabilities and limits.

## Performance

Financial calculations execute outside metadata write transactions. The local adapter
does not impose a network round trip, but serializes simultaneous writers. Workload,
artifact I/O and calculation cost determine observed speed; no universal speedup is
claimed. Measure actual origination/reproduction with identical retained inputs and
separate it from UI responsiveness or future model inference.

An executed THYAO check over retained inputs compares five fresh weekday requests plus
exact inspection per backend on one development Mac. Median elapsed time was about54ms
for SQLite and175ms for local PostgreSQL; every financial report had the same digest.
The first SQLite sample was slower than its median. This small sequential check is
execution evidence, not a general throughput or UI/model-latency benchmark.

See [ADR0007](adr/0007-local-desktop-workspaces.md),
[SQLite application uses](https://www.sqlite.org/whentouse.html) and
[WAL behavior and corrected runtimes](https://www.sqlite.org/wal.html).
