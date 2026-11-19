# Retained macro and context selection

## Intent and approach

Continue the user-authorized full-course queue after financial primitives. Compose
verified retained FX source claims into a bounded as-of context report; add local
news/WebVTT source-claim ingestion. No external source/time/approval certainty is inferred.
Desktop remains subsequent and no financial logic enters interfaces.

## Contract

Extract existing JSON/reference/read-only artifact checks into a shared application
verification module with unchanged issuer output. load_cbrt_fx read-verifies manifest,
source/report and exact importer replay without writes. Context selection uses exact
source manifests from a version-1 index (manifests plus explicit unavailable date/reason
records), one source per date, explicit start and aware cutoff. Strict mode exposes only
refs/exclusions. Descriptive mode requires a naive assumed CBRT fixing clock and uses
Europe/Istanbul aware assumed instants, rejecting ambiguous/nonexistent wall time.
No records after cutoff, outside requested dates or without valid source/unit semantics
enter values. Report retains sources, exclusions, assumptions and bounded summaries;
no missing rates are forward-filled, no absent response is called a holiday.

FX units normalize explicitly as TRY/source Unit under fixed arithmetic; range failures
exclude the affected observation. Summary is descriptive, never an executable quote,
verified historical vintage or causal assessment. Commands are offline, no database.

ContextSource/Item records retain literal untrusted plain news/WebVTT cue text, explicit
source/publication declarations, speaker/channel and media-relative timing. Approval
always stays unverified; no instructor-approved list was supplied. Exact bytes and
source-linked reports are retained. Publication after retrieval, malformed/oversize
input and invalid metadata fail before completed publication. CLI errors are sanitized.

## Verification

Read-only replay/forgery, strict/future/source-date/clock gates, units and gaps, unchanged
issuer baseline, authored parser cases and original-source provenance. Actual retained
FX history supplies a private reproducible descriptive proof. Context examples must be
labelled source claims, not financial facts; ASR/acquisition/approval certification and
policy/CPI/Fed adapters remain separate queued work. No dependencies/SQL/model change.
