# Deterministic research slice

## Intent and scope

Build a reproducible price-only catch-up event study before adding model interpretation.
The user authorizes ownership of the remaining core work and execution of the reviewed
deterministic-first sequence. This slice supplies immutable price snapshots, PostgreSQL
metadata, deterministic measurements, stored reports and offline replay. It does not
claim completion of Phase 4, the full catch-up scenario or the course system.

## Approach

Use the accepted PostgreSQL/private-artifact architecture. A local filesystem artifact
adapter supports isolated tests and offline demonstrations; shared object storage remains
a separate adapter. Publish metadata only after artifacts are finalized and read-verified.
Use Parquet for canonical price data and retain accepted/rejected source captures.
Retries of a publication attempt are idempotent; conflicting retries fail. Refetches get
new identities. Completed manifests/reports are immutable.

Pure analytics consume explicit series and a declared session sequence, without network,
database or model imports. Compare each target against the median of the other selected
peers. Rank latest lag and measure historical forward relative returns. A positive
relative outcome is outperformance; complete closure of the initial gap is separate.
Suppress overlapping events through the longest configured horizon. Report incomplete
horizons without filling data or using information after the analysis date.

Current Yahoo captures have unverified sessions, adjustments and publication timing.
Strict research returns ANALYSIS_UNSAFE. Explicit descriptive mode allows latest-vintage
measurements with coverage limitations, never a candidate/investment recommendation.
Dates supplied by a provider are not certified exchange sessions. A missing or misaligned
bar cannot shorten a configured horizon. The first live demonstration may use only
accepted captures and explicitly configured peers; no ticker-specific formulas.

## Alternatives

SQLite conflicts with the accepted shared metadata architecture. A filesystem-only
manifest store cannot prove PostgreSQL transaction/concurrency behavior. A full general
workflow engine and all scenario implementations are unnecessary for this bounded slice.

## Acceptance

Hand-specified return/event fixtures; missing-session and as-of boundary checks; future
bar invariance; atomic/idempotent/concurrent metadata publication; artifact corruption
and missing-artifact failures; stored report replay without a provider; real isolated
PostgreSQL integration checks; existing suite/lint/types/build remain green.
