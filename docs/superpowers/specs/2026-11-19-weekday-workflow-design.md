# Pinned weekday research workflow

Add one ordered application use case around the pure weekday calculator: load one
immutable snapshot, check source/market/price quality, pin the independent calendar,
calculate only when permitted, publish immutable report and CompletedRun, and replay.
Reuse existing repository/artifact ports and tables; no provider fetch or model calls.
A new workflow module is smaller than generalizing the catch-up workflow or duplicating
storage. The user authorizes implementation and integration when checks pass.

## Contract

`run_weekday(attempt_id, snapshot_id, config, artifacts, repository, *, calendar,
descriptive=False) -> CompletedRun`. Strict mode remains blocked by the snapshot's
hard-false historical eligibility. Rejected source snapshots remain blocked in both
modes. Descriptive mode checks daily dataset/basis, quote currency/units, market timezone,
decoded bar identity/count/uniqueness and retained financial validity. Unexpected sessions
block. Missing scheduled prices remain gaps, with coverage and core exclusions visible.
Integrity failures are operational failures and never publish a completed run.

Use a bounded independently supplied calendar covering source/study history through as-of,
including warm-up for Monday's previous-session return. No dates are inferred from source
row presence. Future prices cannot enter measurements. Pin exact calendar bytes/digest,
input snapshot ID, config, calculation/workflow versions, return units, source-quality
provenance and quarantine lineage. Do not copy provider_metadata with current prices/news
into report evidence. The report records analytical state, block reasons, ordered stages,
measurement output and cost/fill/sample/temporal limitations. Successful descriptive
measurements are INCONCLUSIVE / INVESTIGATE; no confidence/profitability claim.

The same attempt and same inputs/configuration returns the same completed run; changed
parameters conflict. Existing `replay` works without prices/network. Missing/corrupt report
artifacts fail. No schema migration, runtime dependency or root build/CI changes.

CLI `weekday --snapshot UUID --start DATE --split DATE --as-of DATE --per-side-cost-bps
DECIMAL --artifacts PATH [--descriptive] [--attempt-id UUID]` requires explicit cost.
Use existing 0=descriptive success, 1=stored unsafe report, 2=operational/input failure.
Help works offline without a database; failures do not expose connection strings.

This completes only the stored single-series fixed-pattern path. Multi-stock/regime and
statistical robustness, executable fills and strict source/time verification remain.
