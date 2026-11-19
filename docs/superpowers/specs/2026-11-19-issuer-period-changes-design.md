# Issuer period changes

## Intent and approach

Extend source-linked financial interpretation with deterministic prior-year same-window
changes. User has authorized continuous full-course implementation; this is the first
queued slice. Compare within a single source vintage rather than splicing separate
filings or annualizing YTD. Preserve existing issuer report/manifest/replay contracts.

## Contract

Pure compare_issuer_metrics(metrics, descriptive=False) returns one record per metric,
with current/prior references, difference, unit, exclusion reason and false accounting/
definition/historical eligibility flags. Exact prior-year calendar-window matching uses
metric name, source, issuer, scope, currency, period basis and start/end month/day.
Unknown/mismatched declared accounting/measurement/price-level bases, duplicates, missing
inputs, unavailable metrics and extreme arithmetic remain explicit exclusions. Strict
mode computes no numeric changes. Explicit descriptive mode permits same-source margin
fraction-point or leverage multiple-point differences; never relative percentage growth,
improvement labels, causal assessment or independent comparability certification.

publish_issuer_changes(manifest, artifacts, descriptive=False) verifies the retained issuer
chain, calculates changes and publishes a separate version-1 evidence-only artifact with
base refs, mode and counts. Existing issuer report bytes are unchanged. `issuer-changes`
accepts a saved import manifest with bounded reads and sanitized errors, no database.

Optional --compare-issuer-periods on disclosure-reaction requires issuer bindings.
Without the flag baseline report bytes remain unchanged. With it, workflow version3
includes separate changes only for attachments already permitted under descriptive
availability/period gates; strict/future attachments include no changes. Price calculations,
analytical states, source eligibility and existing retry/replay guarantees are unchanged.

## Verification

Independent authored differences, exact period/source/basis/duplicate/arithmetic gates,
strict no-values, source integrity, serialization stability and baseline/retry/CLI checks.
Real private sources provide a descriptive proof with explicit missing/unverified limits.
No SQL/dependency/LLM/source parser change. No real source data or artifacts in Git.
