# Native desktop application

HARNS uses the React/TypeScript interface in the separate HARNS-UI project and a
Python pywebview host. The bundled interface calls the installed HARNS application
through `harns.interfaces.desktop_api.DesktopAPI`. Financial calculations, quality
checks, lifecycle transitions and report rendering stay in Python.

The implemented desktop research panel captures BIST equity prices, selects retained
snapshots, starts controlled weekday studies and opens their saved history/report.
Other application pages contain illustrative presentation data and do not establish
implemented financial workflows. Browser preview clearly marks the native bridge as
unavailable; it cannot perform research through a substitute service or fake result.
No LLM is connected or packaged. The runtime reports `model_connected: false`.

## Workspace and persistence

The launcher creates a local application-data workspace. On macOS the default is
`~/Library/Application Support/HARNS`. Its contents are:

- `harns.sqlite`: immutable snapshot/result metadata and transactional lifecycle history;
- `artifacts/`: content-addressed captures, Parquet prices, configurations and reports;
- `browser/`: native webview preferences and browser state.

A trusted launcher `--workspace /absolute/local/path` override supports local tests.
The browser cannot select arbitrary filesystem paths. The desktop initializes SQLite
through `SQLiteResearchStore.migrate` and ignores `HARNS_DATABASE_URL`; a database
server is not required. Empty workspaces show empty lists. Existing PostgreSQL
workspaces are not automatically copied or synchronized.

Keep the database and artifacts together. Use the consistent backup guidance in
[local SQLite storage](SQLITE_STORAGE.md); copying a live SQLite file alone is not a
complete backup. The [accepted desktop boundary](adr/0007-local-desktop-workspaces.md)
also governs this adapter.

## Four bounded bridge actions

Only these public Python methods are exposed to the native interface:

| Method | Input and behavior |
|---|---|
| `get_workspace()` | Reads actual price snapshots and `weekday_analysis` lifecycle runs, newest first, at most 100 of each; includes local/model runtime flags. |
| `capture_prices(payload)` | Accepts exactly string fields `attempt_id`, `symbol`, `start`, `end`. Acquires through the existing provider adapter and publishes the actual capture. Dates form an exclusive-end interval within calendar coverage; symbols match `[A-Z0-9]{2,12}\.IS`. |
| `start_weekday(payload)` | Accepts exactly `attempt_id` and a strict `WeekdayRequest` document. The application owns origination, quality gates, publication and retry semantics. Returns the verified inspection view and rendered HTML. |
| `inspect_weekday(run_id)` | Reads a retained weekday lifecycle by UUID and returns its verified view and HTML without publishing a new result. |

Each response is a JSON envelope: `{"ok": true, "data": ...}` or
`{"ok": false, "error": {"code": ..., "message": ...}}`. Inputs are limited to
64 KiB of JSON; unknown fields, invalid/zero UUIDs, nonboolean descriptive modes and
nonfinite/nonstring cost values are rejected. Service/path attributes are private.
The bridge exposes no arbitrary SQL, shell commands, policy changes, model invocation
or general method dispatch. Error envelopes omit raw exceptions, SQL and paths.

A weekday request contains `snapshot_id`, `parameters` and an explicit boolean
`descriptive`. Its parameters are string values `start`, `split`, `as_of` and
`per_side_cost_bps`. See [controlled weekday analysis](WEEKDAY_ANALYSIS.md) for the
financial contract and source-quality limits. The interface displays the Python-rendered
report in a sandboxed iframe and performs no financial computation itself.

Matching saved capture attempts return before another provider fetch; changing the
symbol or date range under the same attempt conflicts. Capture operations serialize
within one API instance. A rejected capture remains visibly rejected, with no fabricated
usable bars. Provider failure returns an explicit error. Matching weekday retries retain
their attempt and published result. Navigation preserves the active research panel's
request/result state within the running application.

## Executed verification and remaining delivery limits

The frozen macOS arm64 application opened its bundled native interface and completed a
weekday study over a retained THYAO snapshot with 672 rows. The executed request used
start `2024-01-01`, split `2026-01-01`, as-of `2026-09-10`, per-side cost `12.5` bps and
`descriptive: true`. Its verified output reached `HUMAN_REVIEW_PENDING`, assessment
`INCONCLUSIVE` and analytical state `INVESTIGATE`. Navigating away and returning
preserved the active research state. This is an executed desktop workflow, not evidence
that the underlying source is historically eligible or that human review is complete.

Core validation passed 1884 tests, mypy over 268 source files and Ruff over 402 files.
Bridge tests cover real SQLite origination/retry/inspection, catalog limits/order,
invalid payloads, capture conflict/rejection/provider errors, sanitized envelopes and
prohibition of PostgreSQL connections. Provider tests use controlled fixtures; live
provider capture through the native application remains unverified.

The 95.27 MiB macOS arm64 DMG passed `hdiutil verify`; its mounted application
passed startup against a distinct empty workspace with `PYTHONPATH` and `VIRTUAL_ENV`
unset. The native UI report digest matches the PostgreSQL/SQLite reference execution.
The installed core and wheel match all 151 package source/data files. Developer ID signing, notarization and
Windows/other-platform builds have not been verified. No public download or remote
repository is established by these checks. HARNS-UI is a separate local Git repository
without a configured remote; core commits do not include its UI/launcher source.

## Build and startup reference

The authoritative development, dependency, PyInstaller and startup-check instructions
are in `desktop/README.md` inside HARNS-UI (the sibling project at
`../HARNS-UI/desktop/README.md` relative to the HARNS checkout). Build the UI, install
the matching HARNS core and desktop requirements, then use the host/build commands
there. Bundle output is `desktop/dist/HARNS.app` on macOS. Startup `--check` validates
assets and initializes the workspace; a check alone does not exercise the native UI,
provider acquisition or model inference.

Generated bundles, workspaces, private captures and model weights stay outside core
Git. This document records the implemented boundary and executed evidence; it does not
claim broader scenario UI coverage, LLM integration or full course completion.
