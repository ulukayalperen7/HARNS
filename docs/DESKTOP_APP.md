# Native research workspace

HARNS uses a React/TypeScript research client in HARNS-UI and a Python pywebview native host. Financial calculations, source validation, quality and risk gates, lifecycle transitions and report rendering remain in the HARNS application. The interface contains no simulated market panels or disconnected workflow controls.

## Working application surface

- **Sources:** acquire actual BIST equity prices, inspect retained snapshots and diagnostics, and explicitly derive missing-OHLC exclusions from eligible rejected captures. The original stays retained. No prices are imputed and historical source eligibility is not approved.
- **New study:** originate the controlled weekday request from a usable retained snapshot, or run a registered review of an existing catch-up, weekday, technical-events, disclosure-reaction or FX-stock calculation. A retained review verifies the original calculation; it does not originate a new one.
- **Research history:** search actual saved runs, inspect their verified lifecycle events, quality/risk outcomes and source-linked report. Reports display in a sandboxed iframe.
- **Workspace:** inspect local runtime capability information. No local model or authenticated human-review closure adapter is connected.

One mounted controller preserves request identity and state through navigation. Forms validate dates, source bounds and costs before submission; Python validates again. Unknown write outcomes retain their attempt identity for retry. A failed list refresh cannot turn an already successful publication into a failed write.

## Local persistence

On macOS the default workspace is `~/Library/Application Support/HARNS`. It contains `harns.sqlite`, content-addressed `artifacts/` and native `browser/` preferences. A trusted launcher `--workspace /absolute/local/path` override supports testing. The browser cannot choose arbitrary filesystem paths. The desktop initializes SQLite and does not require PostgreSQL. Existing PostgreSQL workspaces are not automatically synchronized.

Keep the database and artifacts together; follow the consistent backup guidance in [SQLite storage](SQLITE_STORAGE.md). Empty workspaces display empty catalogs. Generated workspaces, captures, model weights and bundles stay outside Git.

## Bounded bridge

| Action | Contract |
|---|---|
| `get_workspace()` | At most100 actual price snapshots, supported retained studies and registered lifecycle runs, plus local/model runtime flags. |
| `capture_prices(payload)` | Exactly `attempt_id`, BIST Yahoo `symbol`, ISO `start` and exclusive `end`; delegates provider acquisition and immutable publication. |
| `quarantine_prices(payload)` | Exactly `attempt_id`, `snapshot_id`; delegates the existing explicit missing-OHLC derivative handler. Never automatic. |
| `start_weekday(payload)` | Exactly `attempt_id`, strict `request`; delegates controlled origination and returns verified view, report HTML and lifecycle events. |
| `review_scenario(payload)` | Exactly `attempt_id`, `source_run_id`, `kind`, exact `as_of`, boolean `descriptive`; delegates registered retained-scenario control. |
| `inspect_run(run_id)` | UUID of a supported retained-review or weekday lifecycle; verifies the result and actual lifecycle events without publication. |

Requests are bounded64KiB JSON with strict keys/types and nonzero UUIDs. Responses use `ok/data` or sanitized `ok:false/error` envelopes. Service attributes stay private. No arbitrary SQL, shell, paths, roles, policy changes, model invocation or general method dispatch are exposed. Matching attempts preserve retry semantics; changed inputs conflict. Inspection retains unsupported-state and integrity failures rather than manufacturing a successful result.

See [weekday requests](WEEKDAY_ANALYSIS.md), [scenario recipes](SCENARIO_RECIPES.md), [workflow control](WORKFLOW_CONTROL.md) and [accepted desktop boundary](adr/0007-local-desktop-workspaces.md) for the authoritative financial and lifecycle contracts.

## Build and delivery

The matching HARNS core wheel and native dependencies are installed in the desktop Python environment. HARNS-UI `desktop/README.md` owns development and build instructions. Build the UI, then run `python desktop/build.py`. On macOS this bundles the local UI/core/resources and produces a verified `HARNS-macos-arm64.dmg` on Apple Silicon. The image contains the app and Applications shortcut, without a user workspace.

`--check` validates bundled assets and initializes an actual workspace without opening a GUI. A startup check alone does not prove native research execution. Developer ID signing/notarization and other-platform desktop packages require separate verification. Live acquisition requires network access; retained research does not call a cloud AI service.

HARNS-UI is a separate locally committed Git repository without a configured remote. Core commits contain the bridge and documentation, while UI/launcher source belongs to that repository.

## Scope limits

New controlled calculation origination is implemented for weekday research. Other desktop scenario actions review existing calculations. Semantic evidence commitment, historical source eligibility, authenticated human approval, the model loop and MCP remain separate work. A successful local calculation or reproducible report does not establish full course completion.
