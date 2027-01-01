# Native research workspace

HARNS uses a React/TypeScript research client in [`ui/`](frontend.md) and a Python pywebview native host in [`ui/desktop/`](native-launcher.md). Financial calculations, source validation, quality and risk gates, lifecycle transitions and report rendering remain in the HARNS application. The compact interface contains no simulated market panels or disconnected workflow controls. Markets opens the reviewed BIST instrument directory and uses sources retained in the local workspace.

## Working application surface

- **Markets:** Search by ticker, name, former ticker, or sector. Star instruments for the local watchlist and screen the saved daily prices. Use **Get prices** to import an authorized file or retrieve data under a provider entitlement. Select a date range, view the source and price basis, and choose **Open in Research** for eligible chart data. Saved reports remain linked to the selected price source. [Market calendar, directory and source rights](../market-data/overview.md)
- **Portfolio:** save or remove dated holdings from the reviewed BIST directory. Quantity and optional user-entered TRY cost per share are retained exactly in the local workspace. Select a price snapshot and exact trading session to calculate a descriptive holding value after confirming the quantity uses the source's adjusted share basis. A missing close or session before acquisition blocks valuation.

- **Research:** choose a question, saved data and period, then run a weekday, technical, sector catch-up, disclosure reaction or FX-stock analysis. Weekday and technical analyses still require the first day of their test period. The registered verification action checks a retained calculation with its original inputs. **Sources** provides acquisition, inspection and explicit missing-OHLC derivatives. **Assistant** provides saved conversations, evidence context and opt-in model actions. [Local chat](../harness/local-chat.md)
- **Reports:** open retained analyses to inspect their conclusions, measurements, source coverage and limitations. Weekday and technical charts show positive outcomes against the same completed counts as the verified measurements. Exact values, lifecycle events, receipts and recovery remain available in advanced details. Eligible descriptive reports retain evidence commitment, verified interpretation and native human review. Closed FX-stock runs can prepare a linked follow-up. Full reports use an empty-sandbox iframe.
- **Settings:** inspect the local workspace and copy the MCP client configuration. [MCP client configuration](../harness/mcp-tools.md)

**Overview** shows loaded workspace records, recent reports and the actions that start analysis or acquire prices. Deterministic analysis and retained reports are available without a model connection.

One mounted controller preserves request identity and state through navigation. Forms validate dates, source bounds and costs before submission; Python validates again. Unknown write outcomes retain their attempt identity for retry. A failed list refresh cannot turn an already successful publication into a failed write.

FX-stock, disclosure reaction, catch-up, weekday and technical forms register immutable server-owned operation identities before
execution. Reports provides paged discovery through advanced recovery, read-only status checks and explicit
resume using pinned inputs. See [durable study operations](../harness/study-operations.md) for
dispatch/cancel, receipt identity, migration and terminal-state contracts.

**New disclosure reaction** accepts retained equity, index and peer snapshots, locally
imported KAP financial HTML or a retained KAP evidence reference, and optional issuer
measurement manifests. Enter an analysis cutoff with a UTC offset. Descriptive analysis
requires explicit timezone and session close assumptions. The verified report shows filing
coverage, the stock/index/peer windows, excluded observations and source-bound fundamentals.
See [disclosure research](../research/commands.md#disclosure-reaction-workflow).

**New FX-stock study** uses a retained TRY equity snapshot and a matching CBRT FX
context. It can attach a macro evidence bundle, local news or WebVTT excerpts at that
same cutoff. The source catalog retains registrations, assumptions, unverified approval
and exclusions. See [FX and macro research](../market-data/macro-context.md#controlled-fx-stock-studies).

## Asset data

Charts display daily, retained observations and their capture date, price basis, units
and scheduled-session coverage. Unavailable prices and volume stay empty. Bollinger
Bands use available preceding sessions and reset at scheduled gaps. The chart excludes
bars after the inclusive cutoff. Comparisons align on the same effective calendar and
compatible units and price basis. The chart identifies whether each schedule comes
from the retained capture or the installed calendar.

Markets can save a named combination of search text, the price-availability filter
and the watchlist filter. Select its name to apply it to the current workspace catalog.

Open **Screener** in Markets, choose a session date and optionally enter inclusive
minimums or maximums for close (TRY per share), session change (%) and volume (shares).
The screen intersects these bounds with the current Markets directory filters. Run it
with empty bounds to see unknowns, or set a bound to require a known value for that metric.
Saved directory filters retain their existing fields.

For each ticker, the screener chooses the newest accepted daily capture whose interval
covers the selected date. Python verifies the retained artifacts and uses the capture's
calendar when available. Each result identifies its snapshot and capture date. Percentage
change uses the immediately preceding scheduled session and both closes from the same
snapshot. A missing row, missing volume or missing previous close leaves the relevant
values unknown. This is a descriptive read of the local workspace with no acquisition.

Markets uses the configured BIST instrument selection. When the chart's calendar differs from the
installed one, the chart keeps its retained schedule and the study shortcut is disabled.
The study form asks for its sample split and mode.

## Local persistence

The launcher selects the workspace and initializes SQLite. The browser cannot
supply arbitrary file paths. Empty workspaces display empty catalogs.
[Workspace selection](native-launcher.md#develop-and-build) · [Storage and backup](../market-data/sqlite-workspace.md#backup-and-restore)

## Bounded bridge

The native chat bridge exposes bounded conversation pages, saved draft evidence and
model preference, with server-assigned turn/stream IDs. It also exposes model readiness,
consent-gated installation, managed startup and host-supplied MCP configuration.
Local model tools can read workspace/run/capability records and invoke one explicitly
configured weekday/technical study per message. The external MCP interface has its
own tool catalog.

| Action | Contract |
|---|---|
| `get_asset_catalog()` | Local BIST registry, dated aliases, listing status, saved-price availability, latest scheduled completed session and workspace watchlist. |
| `get_fx_catalog(payload)`, `get_fx_rates(payload)` | Local or live ECB reference-rate discovery and date ranges. The refresh flag selects network access. |
| `analyze_fx_reference(payload)`, `get_fx_reports()`, `replay_fx_reference(payload)` | Save descriptive reference-rate measurements, list retained reports and reverify the original source chain on replay. |
| `discover_market_instruments(payload)` | Explicitly authorized public ticker or name search through OpenFIGI. Adds discovered identifiers without asserting exchange listing status. |
| `sync_market_registry(payload)` | Validated and rights-attested listing updates from an exchange or licensed reference export. Applies complete batches atomically. |
| `get_market_data_access()`, `set_market_data_key(payload)` | Native market-data credential presence and write/remove operations. Responses contain presence only. |
| `retrieve_licensed_market_prices(payload)` | Rights-attested, dated BIST price request with explicit adjustment choice. Reuses complete recent captures before contacting the configured Twelve Data account. |
| `get_market_screener(payload)` | Exact ISO `session` and `bounds` for `close`, `change_pct` and `volume`, each with inclusive `min` and `max` as decimal strings or null. Returns matching cohort rows with nullable metrics and retained source provenance. |
| `get_asset_sources(payload)` | Exact cohort symbol, bounded retained snapshot list and saved run links. |
| `get_asset_history(payload)` | Snapshot UUID, inclusive start/cutoff, and optional comparison snapshot UUID or null. Returns scheduled rows, source details and null gaps. |
| `get_measurement_catalog(payload)` | Verified summary selectors and report digest for a weekday or technical run. |
| `get_measurement_summaries(payload)` | Digest-bound original summaries, provenance and bounded pagination. |
| `get_workspace()` | At most100 actual price snapshots, supported retained studies and registered lifecycle runs, plus local/model runtime flags. |
| `capture_prices(payload)` | Exactly `attempt_id`, BIST Yahoo `symbol`, ISO `start` and exclusive `end`; delegates provider acquisition and immutable publication. |
| `quarantine_prices(payload)` | Exactly `attempt_id`, `snapshot_id`; delegates the existing explicit missing-OHLC derivative handler. Never automatic. |
| `start_technical(payload)` | Exactly `attempt_id`, strict `TechnicalRequest`; originates a new full-catalogue technical calculation under the pinned lifecycle. |
| `start_catchup(payload)` | Exactly `attempt_id`, strict multi-source request; registers and executes the durable catch-up operation. |
| `get_disclosure_catalog()` | Local KAP evidence records and a bounded list of retained price-window selections. |
| `import_disclosure_input(payload)` | Exact `disclosure_id` and `content_base64` with at most 10 MiB of decoded KAP financial HTML. |
| `verify_disclosure_input(payload)` | Exact `ref`; validate and add an existing KAP evidence object to the local catalog. |
| `retain_issuer_manifest(payload)` | Exact `manifest`; read-verify a structured issuer import and retain its exact reference. |
| `start_disclosure_reaction(payload)` | Exact `attempt_id` and `request`; register and execute the durable disclosure analysis. |
| `get_research_context_catalog(payload)` | Verified FX, macro and source-selection metadata. Omit the payload for the first page or use the returned `next_offset`. Missing or corrupt references are counted as omissions. |
| `register_research_context(payload)` | Exact `kind` and `reference`; register a verifiable retained source from the same artifact store. |
| `import_observed_context(payload)` | Strict source metadata, retrieval timestamp or null, and up to 2 MiB of decoded UTF-8 plaintext or WebVTT. |
| `select_observed_context(payload)` | Pinned source manifest references, assumed availability instants, matching cutoff, query and item/text limits, and explicit observed mode. |
| `start_fx_stock(payload)` | Exact `attempt_id` and `request`; register and execute a durable FX-stock analysis. |
| `commit_study_evidence(payload)` | Exact lifecycle `run_id`; save the registered evidence for a reproduced descriptive FX-stock, weekday, technical, disclosure reaction or catch-up report. |
| `get_study_evidence(payload)` | Exact lifecycle `run_id`; verify the saved evidence and its source, or return null when no evidence has been saved. |
| `verify_study_claims(payload)` | Exact lifecycle `run_id` and bounded `proposal`; verify typed statements against saved evidence. |
| `get_study_interpretation(payload)` | Exact lifecycle `run_id`. Recheck and display the latest saved interpretation attempt without inference, or return null. |
| `start_study_interpretation(payload)` | Exact lifecycle `run_id` and `attempt_id`. Run the local model over committed registered study evidence and retain the checked outcome. An existing attempt replays. |
| `get_study_reviews(payload)` | Exact lifecycle `run_id`. Read up to 20 newest review records and availability of the native review action. |
| `record_study_review(payload)` | Exact lifecycle, interpretation attempt, review and previous-review identities, disposition and note. The native desktop launcher supplies device authentication through Windows Hello or macOS LocalAuthentication. Accepted records append independently of the research lifecycle. |
| `close_study_run(payload)` | Exact lifecycle `run_id` and latest `review_id`. Authenticates the recorded reviewer and closes an eligible descriptive run under its registered evidence policy. Returns the verified retained report. Repeating the closing review reopens the same receipt. |
| `start_weekday(payload)` | Exactly `attempt_id`, strict `request`; delegates controlled origination and returns verified view, report HTML and lifecycle events. |
| `review_scenario(payload)` | Exactly `attempt_id`, `source_run_id`, `kind`, exact `as_of`, boolean `descriptive`; delegates registered retained-scenario control. |
| `inspect_run(run_id)` | UUID of a supported lifecycle; verifies the result and actual lifecycle events without publication. |
| `prepare_study_operation(payload)` | Exact submission_id, kind, request and origin; registers pinned inputs without executing. |
| `execute_study_operation(payload)` | Exact operation_id; executes or reconciles that saved operation. |
| `get_study_operation(payload)` | Exact operation_id; reads authoritative operation/lifecycle/financial receipts and report where available. |
| `list_study_operations(payload)` | Exact offset/limit, at most50 records per metadata page, with next_offset. |
| `cancel_study_operation(payload)` | Exact operation_id; cancels only before dispatch, never cancels dispatched financial work. |

Metadata requests are bounded to 64 KiB of JSON with strict keys/types and nonzero UUIDs. Local file imports have individual file size limits. Responses use `ok/data` or sanitized `ok:false/error` envelopes. Service attributes stay private. No arbitrary SQL, shell, paths, roles, policy changes or general method dispatch are exposed. Bounded local inference is available through chat and the separate study interpretation action. Matching attempts preserve retry semantics; changed inputs conflict. A study whose
strict or descriptive mode disagrees with its disclosure clocks, FX close times or
retained FX/observed context returns `study_mode_mismatch` with the input to change;
other malformed study requests return `invalid_request`. Inspection retains unsupported-state and integrity failures rather than manufacturing a successful result.

See [weekday requests](../research/events/weekday-analysis.md), [technical requests](../research/events/technical-analysis.md), [scenario recipes](../harness/scenario-recipes.md), [workflow control](../harness/workflow-control.md) and [accepted desktop boundary](../../decisions/ADR-0008-local-first-monorepo.md) for the authoritative financial and lifecycle contracts.

## Build and delivery

Use the [native launcher instructions](native-launcher.md) for build, packaging and
startup checks. [Desktop verification](release-verification.md)
records native research coverage and release limits.
