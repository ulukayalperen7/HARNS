# Native research workspace

HARNS uses a React/TypeScript research client in HARNS-UI and a Python pywebview native host. Financial calculations, source validation, quality and risk gates, lifecycle transitions and report rendering remain in the HARNS application. The compact interface contains no simulated market panels or disconnected workflow controls. Chat opens by default; repeated explanatory copy belongs in documentation.

## Working application surface

- **Chat:** selected source/run context, local report citations, bounded tools and durable study cards. Accepted sources open weekday/technical forms or explicitly configured per-message model actions. Responses remain separate from verified research. See [local chat](LOCAL_CHAT.md).

- **Sources:** acquire actual BIST equity prices, inspect retained snapshots and diagnostics, and explicitly derive missing-OHLC exclusions from eligible rejected captures. The original stays retained. No prices are imputed and historical source eligibility is not approved.
- **New study:** originate a controlled weekday or full-catalogue technical request from a usable retained snapshot, or run a registered review of an existing catch-up, weekday, technical-events, disclosure-reaction or FX-stock calculation. A retained review verifies the original calculation; it does not originate a new one.
- **Research history:** discover and reconcile durable study operations after restart, search saved runs and inspect their verified lifecycle events, quality/risk outcomes and source-linked report. Reports display in a sandboxed iframe.
- **Workspace:** inspect local runtime capability information. Local model and [MCP client configuration](MCP_CLIENTS.md) are available; authenticated human-review closure remains unavailable.

One mounted controller preserves request identity and state through navigation. Forms validate dates, source bounds and costs before submission; Python validates again. Unknown write outcomes retain their attempt identity for retry. A failed list refresh cannot turn an already successful publication into a failed write.

Weekday/technical forms register immutable server-owned operation identities before
execution. History provides paged discovery, read-only status checks and explicit
resume using pinned inputs. See [durable study operations](STUDY_OPERATIONS.md) for
dispatch/cancel, receipt identity, migration and terminal-state contracts.

## Local persistence

On macOS the default workspace is `~/Library/Application Support/HARNS`. It contains `harns.sqlite` and content-addressed `artifacts/`. The webview uses a nonpersistent session so bundled UI assets load without a retained browser cache. A trusted launcher `--workspace /absolute/local/path` override supports testing. The browser cannot choose arbitrary filesystem paths. The desktop initializes SQLite and does not require PostgreSQL. Existing PostgreSQL workspaces are not automatically synchronized.

Keep the database and artifacts together; follow the consistent backup guidance in [SQLite storage](SQLITE_STORAGE.md). Empty workspaces display empty catalogs. Generated workspaces, captures, model weights and bundles stay outside Git.

## Bounded bridge

The native chat adapter additionally exposes local runtime status, conversation, UUID-scoped streaming start/read/cancel, managed model startup and host-supplied MCP configuration. Model conversation can read workspace/run/capability records and invoke one explicitly configured weekday/technical study per message. These methods are not external MCP tools.

| Action | Contract |
|---|---|
| `get_workspace()` | At most100 actual price snapshots, supported retained studies and registered lifecycle runs, plus local/model runtime flags. |
| `capture_prices(payload)` | Exactly `attempt_id`, BIST Yahoo `symbol`, ISO `start` and exclusive `end`; delegates provider acquisition and immutable publication. |
| `quarantine_prices(payload)` | Exactly `attempt_id`, `snapshot_id`; delegates the existing explicit missing-OHLC derivative handler. Never automatic. |
| `start_technical(payload)` | Exactly `attempt_id`, strict `TechnicalRequest`; originates a new full-catalogue technical calculation under the pinned lifecycle. |
| `start_weekday(payload)` | Exactly `attempt_id`, strict `request`; delegates controlled origination and returns verified view, report HTML and lifecycle events. |
| `review_scenario(payload)` | Exactly `attempt_id`, `source_run_id`, `kind`, exact `as_of`, boolean `descriptive`; delegates registered retained-scenario control. |
| `inspect_run(run_id)` | UUID of a supported retained-review, technical or weekday lifecycle; verifies the result and actual lifecycle events without publication. |
| `prepare_study_operation(payload)` | Exact submission_id, kind, request and origin; registers pinned inputs without executing. |
| `execute_study_operation(payload)` | Exact operation_id; executes or reconciles that saved operation. |
| `get_study_operation(payload)` | Exact operation_id; reads authoritative operation/lifecycle/financial receipts and report where available. |
| `list_study_operations(payload)` | Exact offset/limit, at most50 records per metadata page, with next_offset. |
| `cancel_study_operation(payload)` | Exact operation_id; cancels only before dispatch, never cancels dispatched financial work. |

Requests are bounded64KiB JSON with strict keys/types and nonzero UUIDs. Responses use `ok/data` or sanitized `ok:false/error` envelopes. Service attributes stay private. No arbitrary SQL, shell, paths, roles, policy changes or general method dispatch are exposed. Financial methods do not invoke a model; the separate chat methods own bounded local inference. Matching attempts preserve retry semantics; changed inputs conflict. Inspection retains unsupported-state and integrity failures rather than manufacturing a successful result.

See [weekday requests](WEEKDAY_ANALYSIS.md), [technical requests](TECHNICAL_ANALYSIS.md), [scenario recipes](SCENARIO_RECIPES.md), [workflow control](WORKFLOW_CONTROL.md) and [accepted desktop boundary](adr/0007-local-desktop-workspaces.md) for the authoritative financial and lifecycle contracts.

## Build and delivery

The matching HARNS core wheel and native dependencies are installed in the desktop Python environment. HARNS-UI `desktop/README.md` owns development and build instructions. Build the UI, then run `python desktop/build.py`. On macOS this bundles the local UI/core/resources and produces a verified `HARNS-macos-arm64.dmg` on Apple Silicon. The image contains the app and Applications shortcut, without a user workspace.

`--check` validates bundled assets and initializes an actual workspace without opening a GUI. A startup check alone does not prove native research execution. Developer ID signing/notarization and other-platform desktop packages require separate verification. Live acquisition requires network access; retained research does not call a cloud AI service.

HARNS-UI is a separate locally committed Git repository without a configured remote. Core commits contain the bridge and documentation, while UI/launcher source belongs to that repository.

## Scope limits

New controlled calculation origination is implemented for weekday and technical research. Other desktop scenario actions review existing calculations. Semantic evidence commitment, historical source eligibility, authenticated human approval, model adaptation/evaluation and authenticated review remain separate work. A successful local calculation or reproducible report does not establish full course completion.
