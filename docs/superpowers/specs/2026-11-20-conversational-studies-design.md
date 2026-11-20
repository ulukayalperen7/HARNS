# Controlled conversational studies

Status: implemented and locally/native/package verified. GitHub integration is tracked by the feature PR.

## Intent and approach
T05 lets the local model invoke an explicitly configured weekday or technical analysis from chat. Financial controls stay in existing Python recipes and durable StudyOperations. A model cannot relax source checks, pick an implicit split/descriptive mode, supply operation identities or reorder financial stages.

A free-form model-generated financial configuration risks implicit assumptions. Routing the internal model through external MCP adds a transport boundary without authority. Use a validated per-message study scope instead: the user fills compact Analysis settings, then asks a natural-language question. The model receives the single relevant action and exact scope. Missing scope leaves read tools available and lists prerequisites. This is one study per submitted turn, not autonomous multi-scenario planning.

## Scope contract
Chat accepts optional `study`. Exact weekday fields: `kind`, `snapshot_id`, `start`, `split`, `as_of`, `descriptive`, `per_side_cost_bps`, `origin`. Exact technical fields replace cost with `preset` equal to `technical-catalog:1`. `origin` contains `conversation_id` and `turn_id`, nonzero UUIDs, correlation only. Snapshot must belong to the frozen selected snapshot IDs. Dates/mode/cost require explicit values. Backend expands technical preset using the current TechnicalEventConfig defaults and pins the expanded request through StudyOperations. No model output can change these settings.

Scope advertises `analyze_weekday` or `analyze_technical`, with exact empty object arguments. The backend generates one submission UUID and reuses its operation for repeated calls within the turn, independent of client stream/provider call IDs. Scope-free requests advertise no calculation actions. `get_capabilities` always describes actually callable tools plus unavailable study prerequisites; it has empty arguments. Existing get_workspace/inspect_run remain bounded. Four total calls/three model turns remain the budget. Full batches validate before any dispatch.

## Stop and durability
StudyOperations.execute gains a trusted optional dispatch_guard around only its short durable dispatch signal. ChatCancellation uses its cancellation lock for this callback; long financial work runs outside the lock. Stop before dispatch creates no calculation; a prepared operation is cancelled before dispatch. Stop after dispatch allows the admitted handler to finish/reconcile and prohibits subsequent calls.

Each registered operation emits `{type: operation, operation: <StudyOperationView without HTML, report:null>}` before and after execution, including uncertainty. Such events survive Stop and failed/malformed final prose. ChatSessions retains a bounded separate latest-operation map and includes its views in read responses so queue errors/cancellation cannot erase financial receipts. Model history still accepts completed text pairs only. History discovers operations after restart; no automatic dispatch or conversation restoration.

## Product behavior
Analysis controls default off and require one accepted selected snapshot. Date fields begin empty; mode defaults strict and descriptive is an explicit checkbox. Technical preset is visible. Scope is copied with the turn; controls changing later cannot affect it. After submission the calculation permission resets off, so retrying a stopped prompt cannot silently create another study. Registered IDs remain in compact operation cards independently of partial text, with Check status/Resume/Open report. Use lifecycle run IDs for reports and never financial receipt IDs. New chat filters prior cards. History refreshes when opened; refresh failures preserve existing receipts.

## Boundaries and acceptance
No new dependencies, SQL schema or external MCP tools. No generic filesystem/network/SQL/review tools. No T06 measurement paging, T08 conversation storage or model training. Scripted and actual unchanged-local-model questions must create saved studies; strict failures stay blocked, descriptive outcomes stay conditional. Exercise invalid sibling calls, forged fields, unknown preset, changed source, missing parameters, repeat calls, Stop before/after dispatch, queue failure, malformed final answer and distinct receipt identities. Run core/UI suites, lint/typechecks, native journey and package checks before completion.
