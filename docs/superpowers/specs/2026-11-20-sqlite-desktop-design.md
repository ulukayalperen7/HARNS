# File-local storage for the desktop workspace

The user chooses SQLite for a downloadable local desktop application. Keep financial
calculations and source/report identities unchanged. The existing React interface is a
separate project; Python owns the application authority, and native UI wiring follows
storage verification.

Implement research and lifecycle adapters over the existing ports. Use canonical JSON
metadata, content-addressed external artifacts, immutable SQL guards, foreign keys,
short BEGIN IMMEDIATE write transactions and consistent read snapshots. Stable attempts
must converge across independent connections; changed content/stale revisions conflict.
Headers and events, and financial runs and their input relations, commit atomically.

Use same-host WAL with a corrected SQLite runtime and full synchronous writes. Reads
must not create databases. Initialization is explicit, transactional and checksum pinned.
CLI `--database PATH` chooses SQLite over environment-selected PostgreSQL; existing
PostgreSQL behavior and migration bytes remain supported. No data synchronization or
automatic import is inferred.

The delivery proof compares actual weekday results across both stores, replays all
five retained scenario kinds, checks concurrency/rollback, and verifies installed-wheel
execution with no PostgreSQL connection. Small local timings are measurements of that
workload only, not a general performance guarantee or proof of native desktop delivery.
